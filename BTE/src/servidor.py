"""Versão web do BioToEducation: o Python roda no servidor e o aluno só abre o site.

Rodar em desenvolvimento (na pasta BTE):   python src/servidor.py
e abrir http://localhost:8000

Variáveis de ambiente (no Render: painel do serviço > Environment):
  BTE_MONGO_URI   conexão do MongoDB; sem ela, o site funciona sem login
  NCBI_API_KEY    opcional; sobe o limite do NCBI de 3 para 10 buscas por segundo
  PORT            porta (o Render define sozinho)
"""

import asyncio
import logging
import os
from concurrent.futures import ThreadPoolExecutor

import uvicorn
from flet_web import fastapi as flet_web

from bte import algoritmo, config, database
from main import PASTA_ASSETS, main

# Limites menores que os do computador: a memória é dividida por toda a turma.
config.TAMANHO_MAXIMO = 5 * 1024 * 1024
algoritmo.LIMITE_ALINHAMENTO = 60_000_000

SESSAO_SEGUNDOS = 15 * 60  # tempo para voltar ao mesmo ponto depois de fechar a aba


def _aquecer_banco() -> None:
    try:
        database.aquecer()
    except database.ErroBanco as erro:
        # o site continua no ar; quem tentar entrar vê a mensagem de erro
        logging.getLogger("uvicorn.error").warning("Banco indisponível: %s", erro)


async def _preparar() -> None:
    # Banco e NCBI passam o tempo esperando a rede. O padrão do Python seria de
    # poucas threads, e as buscas de uma turma segurariam o login dos outros.
    asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(max_workers=32))
    asyncio.get_running_loop().run_in_executor(None, _aquecer_banco)  # sem esperar terminar


app = flet_web.FastAPI(on_startup=[_preparar], docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/saude")
async def saude() -> dict[str, str]:
    return {"status": "ok", "versao": config.VERSAO}


app.mount(
    "/",
    flet_web.app(
        main,
        assets_dir=PASTA_ASSETS,
        app_name="BioToEducation",
        app_short_name="BTE",
        app_description="Transcrição, tradução e comparação de genes para o ensino de biologia.",
        session_timeout_seconds=SESSAO_SEGUNDOS,
    ),
)

if __name__ == "__main__":
    # No Render existe PORT e é preciso aceitar conexões de fora; no seu PC, só as locais.
    porta = os.environ.get("PORT")
    uvicorn.run(app, host="0.0.0.0" if porta else "127.0.0.1", port=int(porta or 8000), ws="websockets-sansio")
