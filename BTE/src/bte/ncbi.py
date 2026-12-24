"""Busca no NCBI via E-utilities (https://www.ncbi.nlm.nih.gov/books/NBK25501/)."""

from __future__ import annotations

import html
import re
import threading
import time
from dataclasses import dataclass
from functools import lru_cache

import requests

from . import config

URL_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
TIMEOUT = 20
MAX_RESULTADOS = 50

# nome mostrado -> (banco no E-utilities, caminho da página no site, tem FASTA?)
BANCOS: dict[str, tuple[str, str, bool]] = {
    "Genoma (Nucleotide)": ("nucleotide", "nuccore", True),
    "Protein": ("protein", "protein", True),
    "Gene": ("gene", "gene", False),
    "PubMed": ("pubmed", "pubmed", False),
    "PubMed Central": ("pmc", "pmc/articles/PMC", False),
    "SRA": ("sra", "sra", False),
    "GEO Profiles": ("geoprofiles", "geoprofiles", False),
}

_sessao = requests.Session()
_sessao.headers["User-Agent"] = "BioToEducation"


class ErroNCBI(Exception):
    pass


@dataclass(frozen=True)
class Resultado:
    uid: str
    titulo: str
    banco: str

    @property
    def url_pagina(self) -> str:
        _, caminho, _ = BANCOS[self.banco]
        if self.banco == "PubMed":
            return f"https://pubmed.ncbi.nlm.nih.gov/{self.uid}/"
        if self.banco == "PubMed Central":
            return f"https://www.ncbi.nlm.nih.gov/{caminho}{self.uid}/"
        return f"https://www.ncbi.nlm.nih.gov/{caminho}/{self.uid}"

    @property
    def tem_fasta(self) -> bool:
        return BANCOS[self.banco][2]


_trava = threading.Lock()
_ultima_chamada = 0.0
TENTATIVAS = 4


def _intervalo_minimo() -> float:
    # Limite do NCBI: 3 req/s sem chave de API, 10 req/s com NCBI_API_KEY.
    return 0.11 if config.obter("NCBI_API_KEY") else 0.35


def _aguardar_vez() -> None:
    global _ultima_chamada
    with _trava:
        espera = _ultima_chamada + _intervalo_minimo() - time.monotonic()
        if espera > 0:
            time.sleep(espera)
        _ultima_chamada = time.monotonic()


def _get(endpoint: str, stream: bool = False, **params) -> requests.Response:
    params.setdefault("tool", "BioToEducation")
    chave = config.obter("NCBI_API_KEY")
    if chave:
        params.setdefault("api_key", chave)
    for tentativa in range(TENTATIVAS):
        _aguardar_vez()
        try:
            resposta = _sessao.get(URL_BASE + endpoint, params=params, timeout=TIMEOUT, stream=stream)
        except requests.Timeout as e:
            raise ErroNCBI("O NCBI demorou demais para responder. Tente novamente.") from e
        except requests.RequestException as e:
            raise ErroNCBI("Sem conexão com o NCBI. Verifique sua internet.") from e
        # 429 = muitas requisições (comum quando a turma toda usa o mesmo IP)
        if resposta.status_code in (429, 502, 503) and tentativa < TENTATIVAS - 1:
            try:
                espera = float(resposta.headers.get("Retry-After", ""))
            except ValueError:
                espera = 0.0
            resposta.close()
            time.sleep(min(max(espera, 1.0 * 2 ** tentativa), TIMEOUT))
            continue
        break
    if resposta.status_code == 429:
        raise ErroNCBI("O NCBI recebeu muitas buscas ao mesmo tempo. Aguarde alguns segundos e tente de novo.")
    if not resposta.ok:
        raise ErroNCBI(f"O NCBI respondeu com erro {resposta.status_code}. Tente novamente mais tarde.")
    return resposta


def buscar(termo: str, banco: str) -> tuple[list[Resultado], int]:
    """Retorna até MAX_RESULTADOS resultados e o total encontrado."""
    termo = " ".join((termo or "").split())
    if not termo:
        raise ErroNCBI("Digite um termo de pesquisa.")
    resultados, total = _buscar(termo, banco)
    return list(resultados), total


# Na versão web a turma toda costuma buscar o mesmo termo: só a 1ª busca vai ao NCBI.
@lru_cache(maxsize=128)
def _buscar(termo: str, banco: str) -> tuple[tuple[Resultado, ...], int]:
    db = BANCOS[banco][0]

    try:
        dados = _get("esearch.fcgi", db=db, term=termo, retmax=MAX_RESULTADOS, retmode="json").json()
        ids = dados["esearchresult"]["idlist"]
        total = int(dados["esearchresult"].get("count", len(ids)))
    except (ValueError, KeyError) as e:
        raise ErroNCBI("Resposta inesperada do NCBI na busca.") from e
    if not ids:
        return (), 0

    try:
        sumario = _get("esummary.fcgi", db=db, id=",".join(ids), retmode="json").json()["result"]
    except (ValueError, KeyError) as e:
        raise ErroNCBI("Resposta inesperada do NCBI ao buscar os detalhes.") from e

    resultados = []
    for uid in sumario.get("uids", []):
        item = sumario.get(uid, {})
        titulo = item.get("title") or item.get("description") or item.get("name")
        if not titulo and "expxml" in item:  # SRA guarda o título dentro de um XML
            achado = re.search(r"<Title>(.*?)</Title>", item["expxml"], re.S)
            titulo = html.unescape(achado.group(1)).strip() if achado else None
        if titulo:
            resultados.append(Resultado(uid, titulo, banco))
    return tuple(resultados), total


@lru_cache(maxsize=8)
def baixar_fasta(resultado: Resultado) -> str:
    db = BANCOS[resultado.banco][0]
    # Lê aos poucos: um cromossomo inteiro tem centenas de MB e esgotaria a memória.
    dados = bytearray()
    try:
        with _get("efetch.fcgi", stream=True, db=db, id=resultado.uid, rettype="fasta", retmode="text") as resposta:
            for parte in resposta.iter_content(64 * 1024):
                dados += parte
                if len(dados) > config.TAMANHO_MAXIMO:
                    raise ErroNCBI(
                        f"Essa sequência passa de {config.TAMANHO_MAXIMO // 1024**2} MB. "
                        "Escolha um gene ou mRNA em vez do genoma inteiro."
                    )
    except requests.RequestException as e:
        raise ErroNCBI("A conexão com o NCBI caiu durante o download. Tente novamente.") from e
    texto = dados.decode("utf-8", errors="replace")
    if not texto.lstrip().startswith(">"):
        raise ErroNCBI("O NCBI não retornou uma sequência FASTA para esse item.")
    return texto
