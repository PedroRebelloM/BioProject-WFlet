from types import SimpleNamespace

import bcrypt
import pytest

from bte import config, database, ncbi


class _Colecao(list):
    """O mínimo de uma collection do MongoDB, em memória."""

    def find_one(self, filtro, projecao=None):
        return next((dict(d) for d in self if all(d.get(k) == v for k, v in filtro.items())), None)

    def insert_one(self, doc):
        self.append(doc)


@pytest.fixture
def banco(monkeypatch):
    db = SimpleNamespace(users=_Colecao())
    monkeypatch.setattr(database, "_db", lambda: db)
    gerar_sal = bcrypt.gensalt
    monkeypatch.setattr(bcrypt, "gensalt", lambda: gerar_sal(4))  # custo mínimo: testes rápidos
    database._falhas.clear()
    return db


def _registrar(senha="segredo1"):
    database.registrar_usuario("Ana", "Escola", "Aluna", "Ana@x.com", senha)


def test_login_e_bloqueio_por_tentativas(banco, monkeypatch):
    _registrar()
    for _ in range(database.TENTATIVAS_LOGIN - 1):
        assert database.autenticar("ana@x.com", "errada") is None
    usuario = database.autenticar("ANA@x.com", "segredo1")  # o login certo zera a contagem
    assert usuario["nome"] == "Ana" and "senha" not in usuario

    for _ in range(database.TENTATIVAS_LOGIN):
        assert database.autenticar("ana@x.com", "errada") is None
    with pytest.raises(database.ErroBanco, match="Muitas tentativas"):
        database.autenticar("ana@x.com", "segredo1")
    monkeypatch.setattr(database, "BLOQUEIO_LOGIN", 0)  # passou o tempo de bloqueio
    assert database.autenticar("ana@x.com", "segredo1")


def test_falha_de_rede_nao_bloqueia_a_conta(monkeypatch):
    from pymongo.errors import ServerSelectionTimeoutError

    def cair():
        raise ServerSelectionTimeoutError("fora do ar")

    database._falhas.clear()
    monkeypatch.setattr(database, "_db", cair)
    for _ in range(database.TENTATIVAS_LOGIN + 2):
        with pytest.raises(database.ErroBanco, match="Não foi possível falar"):
            database.autenticar("ana@x.com", "segredo1")


def test_senha_longa_demais(banco):
    with pytest.raises(database.ErroBanco, match="longa demais"):
        _registrar("é" * 40)
    _registrar("a" * 72)
    assert database.autenticar("ana@x.com", "b" * 100) is None  # não quebra


class _Resposta:
    status_code, ok, headers = 200, True, {}

    def __init__(self, corpo):
        self.corpo = corpo

    def iter_content(self, _):
        yield from self.corpo

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass


def test_download_do_ncbi_tem_limite(monkeypatch):
    lidos = []

    def genoma():
        yield b">cromossomo\n"
        for i in range(1000):
            lidos.append(i)
            yield b"A" * 1024

    monkeypatch.setattr(config, "TAMANHO_MAXIMO", 10 * 1024)
    monkeypatch.setattr(ncbi, "_aguardar_vez", lambda: None)
    monkeypatch.setattr(ncbi._sessao, "get", lambda *a, **k: _Resposta(genoma()))
    with pytest.raises(ncbi.ErroNCBI, match="genoma inteiro"):
        ncbi.baixar_fasta(ncbi.Resultado("teste-limite", "x", "Genoma (Nucleotide)"))
    assert len(lidos) < 20


def test_busca_repetida_usa_o_cache(monkeypatch):
    chamadas = []

    class Json:
        def __init__(self, dados):
            self.json = lambda: dados

    def get(endpoint, **_):
        chamadas.append(endpoint)
        if endpoint.startswith("esearch"):
            return Json({"esearchresult": {"idlist": ["1"], "count": "1"}})
        return Json({"result": {"uids": ["1"], "1": {"title": "TNF"}}})

    monkeypatch.setattr(ncbi, "_get", get)
    ncbi._buscar.cache_clear()
    primeira = ncbi.buscar(" TNF  humano ", "Gene")
    assert ncbi.buscar("TNF humano", "Gene") == primeira
    assert primeira[0][0].titulo == "TNF"
    assert len(chamadas) == 2
    ncbi._buscar.cache_clear()
