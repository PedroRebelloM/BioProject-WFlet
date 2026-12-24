import random
from pathlib import Path

import pytest

from bte import algoritmo as alg
from bte.estado import Estado, Gene, PASTA_EXEMPLOS

REFERENCIAS = Path(__file__).parent / "dados"


def test_ler_fasta_varios_registros_minusculas_e_crlf():
    texto = ">seq1 primeira\r\natg\r\ncca\r\n>seq2\nggg ttt\n"
    regs = alg.ler_fasta(texto)
    assert [r.identificador for r in regs] == ["seq1", "seq2"]
    assert regs[0].sequencia == "ATGCCA"
    assert regs[1].sequencia == "GGGTTT"


def test_ler_fasta_sem_cabecalho():
    assert alg.ler_fasta("acgt\nacgt")[0].sequencia == "ACGTACGT"


def test_ler_fasta_vazio_gera_erro():
    with pytest.raises(ValueError):
        alg.ler_fasta(">so cabecalho\n")


def test_transcricao_fita_codificante():
    assert alg.transcrever("ATGGCCTAA") == "AUGGCCUAA"
    assert alg.fita_molde("ATGC") == "TACG"


def test_traducao_correta():
    # ATG GCC TGG TAA -> Met Ala Trp Parada
    a = alg.analisar("ATGGCCTGGTAAGC")
    assert a.aminoacidos == ("Met", "Ala", "Trp", "Parada")
    assert a.sobra == "GC"


def test_traducao_base_ambigua():
    assert alg.traduzir("AUGNNN") == ["Met", alg.AMINOACIDO_DESCONHECIDO]


def test_comparacao_mesmo_tamanho_nao_quebra():
    # Na versão anterior, sequências do mesmo tamanho causavam NameError.
    c = alg.comparar("ACGT", "ACCT")
    assert c.alinhamento == "AC-T"
    assert c.iguais == 3
    assert c.porcentagem(4) == 75.0
    assert "mesmo tamanho" in c.resumo("A", "B", "bases")


def test_comparacao_tamanhos_diferentes():
    c = alg.comparar("ACGTAA", "ACG")
    assert c.alinhamento == "ACG---"
    assert c.porcentagem(c.tamanho_a) == 50.0
    assert c.porcentagem(c.tamanho_b) == 100.0


def test_comparacao_proteinas_por_aminoacido():
    c = alg.comparar(("Met", "Ala", "Trp"), ("Met", "Ala", "Cys"))
    assert c.iguais == 2
    assert c.alinhamento == "Met - Ala - -"


# ------------------------------------------------------------------- ORF
def test_orf_ignora_inicio_do_mrna_e_para_na_parada():
    orf = alg.encontrar_orf("GG" + "AUGGCCUGGUAA" + "GCGC")
    assert orf.aminoacidos == ("Met", "Ala", "Trp")
    assert (orf.inicio, orf.fim, orf.fase, orf.completa) == (2, 14, 3, True)


def test_orf_escolhe_a_maior_entre_as_fases():
    assert len(alg.encontrar_orf("AUGUAA" + "C" + "AUGGCCGCCUGA").aminoacidos) == 3


def test_orf_completa_vence_incompleta_maior():
    orf = alg.encontrar_orf("AUGGCCUAA" + "AUG" + "GCC" * 10)
    assert orf.completa and len(orf.aminoacidos) == 2


def test_orf_incompleta_e_ausente():
    orf = alg.encontrar_orf("AUGGCCGC")
    assert not orf.completa
    assert (orf.aminoacidos, orf.fim) == (("Met", "Ala"), 6)
    assert alg.encontrar_orf("GCCGCC") is None
    assert alg.encontrar_orf("") is None


@pytest.mark.parametrize("mrna, proteina", [("NM_000594.4", "NP_000585.2"), ("NM_000546.6", "NP_000537.3")])
def test_orf_do_mrna_e_a_proteina_oficial_do_ncbi(mrna, proteina):
    gene = Gene.de_arquivo(REFERENCIAS / f"{mrna}.fasta")
    oficial = Gene.de_arquivo(REFERENCIAS / f"{proteina}.fasta")
    assert not gene.eh_proteina and not gene.registro.eh_genomico
    assert oficial.eh_proteina
    assert gene.proteina == oficial.proteina


# ---------------------------------------------------- arquivos de proteína
def test_proteina_detectada_pelas_letras_e_pelo_codigo():
    assert Gene.de_texto("x.faa", "MEEPQSD*").proteina == ("Met", "Glu", "Glu", "Pro", "Gln", "Ser", "Asp")
    assert Gene.de_texto("x.faa", ">NP_1.1\nGATTACA").eh_proteina
    assert not Gene.de_texto("x.fna", "ACGTNRYSWKMBDHV").eh_proteina
    assert not Gene.de_texto("x.fna", "ACGU").eh_proteina


def test_proteina_nao_pode_ser_transcrita():
    with pytest.raises(ValueError):
        Gene.de_texto("x.faa", "MEEP").analise


# ------------------------------------------------- alinhamento com lacunas
def _custo_classico(a, b):
    anterior = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        linha = [i]
        for j, y in enumerate(b, 1):
            linha.append(min(anterior[j] + 1, linha[-1] + 1, anterior[j - 1] + (x != y)))
        anterior = linha
    return anterior[-1]


def test_alinhamento_igual_a_matriz_classica():
    sorteio = random.Random(1)
    for _ in range(2000):
        a = "".join(sorteio.choices("ACGT", k=sorteio.randint(0, 12)))
        b = "".join(sorteio.choices("ACGT", k=sorteio.randint(0, 12)))
        r = alg.alinhar(a, b)
        assert "".join(x or "" for x in r.a) == a
        assert "".join(x or "" for x in r.b) == b
        assert r.trocas + r.lacunas == _custo_classico(a, b)


def test_uma_insercao_nao_derruba_a_semelhanca():
    a = "ACGTTGCAAC" * 5
    b = "G" + a
    assert alg.comparar(a, b).iguais < 25
    r = alg.alinhar(a, b)
    assert (r.iguais, r.trocas, r.lacunas) == (50, 0, 1)


def test_alinhamento_em_blocos():
    assert alg.alinhar("ACGTT", "ACTT").em_blocos(3) == "A 1 ACG\n    ||\nB 1 AC-\n\nA 4 TT\n    ||\nB 3 TT"
    assert alg.alinhar(("Met", "Ala"), ("Met",)).em_blocos() == "A 1 Met Ala\n    |||\nB 1 Met ---"


def test_alinhamento_grande_demais():
    with pytest.raises(alg.SequenciaGrandeDemais):
        alg.alinhar("A" * 20_000, "A" * 20_000)


def test_sequencia_vazia_nao_divide_por_zero():
    assert alg.comparar("", "").porcentagem(0) == 0.0


def test_exemplos_carregam_primeiro_registro():
    estado = Estado()
    assert estado.a.nome == "tumorNecrosis.fna"
    assert len(estado.a.registros) == 9
    assert estado.a.registro.identificador == "NC_000006.12:31575565-31578336"
    assert len(estado.a.sequencia) == 2772
    # TNF humano: a região do gene começa com sequência conhecida
    assert estado.a.sequencia.startswith("AGCAGACGCTCCCTCAGCAAGGACAGC")
    assert estado.b.registro.identificador.startswith("NC_000017.11")


def test_cache_de_analise():
    gene = Gene.de_arquivo(PASTA_EXEMPLOS / "tumorProtein.fna")
    assert gene.analise is gene.analise  # não recalcula ao trocar de tela
