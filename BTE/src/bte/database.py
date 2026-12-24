"""Acesso ao MongoDB (usuários e arquivos enviados).

Um único MongoClient é reaproveitado por todo o app: abrir um cliente novo a
cada operação (como na versão anterior) custava DNS + TLS + autenticação a
cada clique.
"""

from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from . import config

SENHA_MAXIMA = 72  # limite do bcrypt, em bytes

# Proteção contra quem tenta adivinhar senhas. O bloqueio é por conta, e não
# por IP, porque uma escola inteira costuma sair pelo mesmo IP.
TENTATIVAS_LOGIN = 5
BLOQUEIO_LOGIN = 120  # segundos


class ErroBanco(Exception):
    """Erro com mensagem pronta para mostrar ao usuário."""


_cliente = None
_trava = threading.Lock()


def _db():
    global _cliente
    uri = config.mongo_uri()
    if not uri:
        raise ErroBanco(
            "Banco de dados não configurado. Defina BTE_MONGO_URI no arquivo .env "
            "(veja .env.example) ou use o modo offline."
        )
    with _trava:
        if _cliente is None:
            from pymongo import MongoClient  # import tardio: abre o app mais rápido

            _cliente = MongoClient(
                uri,
                serverSelectionTimeoutMS=8000,
                connectTimeoutMS=8000,
                appname="BioToEducation",
            )
    return _cliente[config.NOME_BANCO]


def aquecer() -> None:
    """Abre a conexão antes do primeiro login (ela leva vários segundos)."""
    _executar(lambda: _db().command("ping"))


def _executar(funcao):
    """Traduz falhas de rede/servidor em mensagens amigáveis."""
    from pymongo.errors import PyMongoError

    try:
        return funcao()
    except ErroBanco:
        raise
    except PyMongoError as e:
        raise ErroBanco(
            "Não foi possível falar com o banco de dados. Verifique sua internet "
            f"e tente novamente. ({type(e).__name__})"
        ) from e


_falhas: dict[str, tuple[int, float]] = {}  # email -> (falhas seguidas, hora da última)
_trava_falhas = threading.Lock()


def _reservar_tentativa(email: str) -> None:
    """Conta a tentativa ANTES de conferir a senha; o login certo zera a conta."""
    agora = time.monotonic()
    with _trava_falhas:
        for chave in [c for c, (_, quando) in _falhas.items() if agora - quando >= BLOQUEIO_LOGIN]:
            del _falhas[chave]
        falhas = _falhas.get(email, (0, agora))[0]
        if falhas >= TENTATIVAS_LOGIN:
            raise ErroBanco("Muitas tentativas com esse email. Aguarde 2 minutos e tente de novo.")
        _falhas[email] = (falhas + 1, agora)


def _liberar_tentativas(email: str) -> None:
    with _trava_falhas:
        _falhas.pop(email, None)


_EMAIL = re.compile(r"^[A-Za-z0-9_.+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$")


def email_valido(email: str) -> bool:
    return bool(_EMAIL.match(email or ""))


def registrar_usuario(nome: str, instituicao: str, cargo: str, email: str, senha: str) -> None:
    import bcrypt

    email = (email or "").strip().lower()
    if not all(v and v.strip() for v in (nome, instituicao, cargo, email, senha)):
        raise ErroBanco("Preencha todos os campos.")
    if not email_valido(email):
        raise ErroBanco("Email inválido.")
    if len(senha) < 6:
        raise ErroBanco("A senha deve ter pelo menos 6 caracteres.")
    if len(senha.encode("utf-8")) > SENHA_MAXIMA:
        raise ErroBanco("Senha longa demais (máximo de 72 caracteres; acentos contam como dois).")

    def operacao():
        db = _db()
        if db.users.find_one({"email": email}, {"_id": 1}):
            raise ErroBanco("Já existe uma conta com esse email.")
        db.users.insert_one(
            {
                "nome": nome.strip(),
                "instituicao": instituicao.strip(),
                "cargo": cargo.strip(),
                "email": email,
                "senha": bcrypt.hashpw(senha.encode("utf-8"), bcrypt.gensalt()),
            }
        )

    _executar(operacao)


def autenticar(email: str, senha: str) -> dict | None:
    import bcrypt

    email = (email or "").strip()
    if not email or not senha:
        return None
    _reservar_tentativa(email.lower())

    def operacao():
        db = _db()
        # contas antigas podem ter sido gravadas com maiúsculas no email
        usuario = db.users.find_one({"email": email.lower()}) or db.users.find_one({"email": email})
        if not usuario:
            return None
        hash_salvo = usuario.get("senha")
        if isinstance(hash_salvo, str):
            hash_salvo = hash_salvo.encode("utf-8")
        if hash_salvo and bcrypt.checkpw(senha.encode("utf-8")[:SENHA_MAXIMA], hash_salvo):
            usuario.pop("senha", None)
            return usuario
        return None

    try:
        usuario = _executar(operacao)
    except ErroBanco:
        _liberar_tentativas(email.lower())  # falha de rede não conta como senha errada
        raise
    if usuario:
        _liberar_tentativas(email.lower())
    return usuario


@dataclass(frozen=True)
class ArquivoSalvo:
    id: object
    nome: str
    tamanho: int | None
    enviado_em: datetime | None


def _nome_do_caminho(caminho: str) -> str:
    # registros antigos guardavam o caminho completo (Windows ou Unix)
    return re.split(r"[\\/]", caminho or "")[-1] or "arquivo"


def salvar_arquivo(user_id, nome: str, dados: bytes) -> None:
    if len(dados) > config.TAMANHO_MAXIMO:
        raise ErroBanco(f"Arquivo grande demais (máximo de {config.TAMANHO_MAXIMO // 1024**2} MB).")
    nome = _nome_do_caminho(nome)

    def operacao():
        _db().files.insert_one(
            {
                "user_id": user_id,
                "nome": nome,
                "file_path": nome,  # compatibilidade com a versão anterior
                "file_data": dados,
                "tamanho": len(dados),
                "enviado_em": datetime.now(timezone.utc),
            }
        )

    _executar(operacao)


def listar_arquivos(user_id) -> list[ArquivoSalvo]:
    def operacao():
        # projeção: NÃO baixa o conteúdo dos arquivos só para listar os nomes
        cursor = _db().files.find(
            {"user_id": user_id},
            {"nome": 1, "file_path": 1, "tamanho": 1, "enviado_em": 1},
        ).sort("_id", -1)
        return [
            ArquivoSalvo(
                id=doc["_id"],
                nome=doc.get("nome") or _nome_do_caminho(doc.get("file_path", "")),
                tamanho=doc.get("tamanho"),
                enviado_em=doc.get("enviado_em"),
            )
            for doc in cursor
        ]

    return _executar(operacao)


def baixar_arquivo(user_id, arquivo_id) -> tuple[str, bytes]:
    def operacao():
        # filtra também pelo usuário: ninguém baixa arquivo de outra conta
        doc = _db().files.find_one({"_id": arquivo_id, "user_id": user_id})
        if not doc or doc.get("file_data") is None:
            raise ErroBanco("Arquivo não encontrado no banco de dados.")
        nome = doc.get("nome") or _nome_do_caminho(doc.get("file_path", ""))
        return nome, bytes(doc["file_data"])

    return _executar(operacao)


def excluir_arquivo(user_id, arquivo_id) -> None:
    _executar(lambda: _db().files.delete_one({"_id": arquivo_id, "user_id": user_id}))
