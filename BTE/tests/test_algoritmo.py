import pytest

from bte import algoritmo as alg
from bte.estado import Estado, Gene, PASTA_EXEMPLOS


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
    c = alg.comparar_proteinas("ATGGCCTGG", "ATGGCATGC")  # Met Ala Trp x Met Ala Cys
    assert c.iguais == 2
    assert c.alinhamento == "Met - Ala - -"


def test_sequencia_vazia_nao_divide_por_zero():
    assert alg.comparar("", "").porcentagem(0) == 0.0


def test_exemplos_carregam_primeiro_registro():
    estado = Estado()
    assert estado.a.nome == "tumorNecrosis.fna"
    assert len(estado.a.registros) == 9
    assert estado.a.registro.identificador == "NC_000006.12:31575565-31578336"
    assert len(estado.a.dna) == 2772
    # TNF humano: a região do gene começa com sequência conhecida
    assert estado.a.dna.startswith("AGCAGACGCTCCCTCAGCAAGGACAGC")
    assert estado.b.registro.identificador.startswith("NC_000017.11")


def test_cache_de_analise():
    gene = Gene.de_arquivo(PASTA_EXEMPLOS / "tumorProtein.fna")
    assert gene.analise is gene.analise  # não recalcula ao trocar de tela
