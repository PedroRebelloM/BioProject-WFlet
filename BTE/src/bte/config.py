"""Configuração do app (lida de variáveis de ambiente ou de um arquivo .env).

A string de conexão do MongoDB NUNCA deve ficar no código nem no Git.
Ordem de busca do valor de BTE_MONGO_URI:
  1. variável de ambiente BTE_MONGO_URI;
  2. arquivo src/.env (ignorado pelo Git; se existir na hora do build,
     vai junto no executável/apk);
  3. arquivo ~/.bte/.env no computador do usuário.
"""

from __future__ import annotations

import os
from pathlib import Path

VERSAO = "2.0.0"
NOME_BANCO = "usuarios"

# Maior arquivo aceito (documentos do MongoDB têm limite de 16 MB).
# A versão web usa um limite menor: veja servidor.py.
TAMANHO_MAXIMO = 15 * 1024 * 1024

_PASTA_SRC = Path(__file__).resolve().parent.parent
_ARQUIVOS_ENV = (_PASTA_SRC / ".env", Path.home() / ".bte" / ".env")


def _ler_env(caminho: Path) -> dict[str, str]:
    valores: dict[str, str] = {}
    try:
        linhas = caminho.read_text(encoding="utf-8").splitlines()
    except OSError:
        return valores
    for linha in linhas:
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        valores[chave.strip()] = valor.strip().strip('"').strip("'")
    return valores


def obter(chave: str, padrao: str | None = None) -> str | None:
    if os.environ.get(chave):
        return os.environ[chave]
    for arquivo in _ARQUIVOS_ENV:
        valor = _ler_env(arquivo).get(chave)
        if valor:
            return valor
    return padrao


def mongo_uri() -> str | None:
    return obter("BTE_MONGO_URI")
