"""Acesso ao MongoDB (usuários e arquivos enviados).

Um único MongoClient é reaproveitado por todo o app: abrir um cliente novo a
cada operação (como na versão anterior) custava DNS + TLS + autenticação a
cada clique.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from datetime import datetime, timezone

from . import config

TAMANHO_MAXIMO = 15 * 1024 * 1024  # documentos do MongoDB têm limite de 16 MB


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

    def operacao():
        db = _db()
        # contas antigas podem ter sido gravadas com maiúsculas no email
        usuario = db.users.find_one({"email": email.lower()}) or db.users.find_one({"email": email})
        if not usuario:
            return None
        hash_salvo = usuario.get("senha")
        if isinstance(hash_salvo, str):
            hash_salvo = hash_salvo.encode("utf-8")
        if hash_salvo and bcrypt.checkpw(senha.encode("utf-8"), hash_salvo):
            usuario.pop("senha", None)
            return usuario
        return None

    return _executar(operacao)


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
    if len(dados) > TAMANHO_MAXIMO:
        raise ErroBanco("Arquivo grande demais (máximo de 15 MB).")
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
