"""Núcleo de bioinformática do BioToEducation.

Python puro (sem Biopython) para que o app rode também em Android/iOS.
Todas as funções são puras e os resultados pesados ficam em cache, então
trocar de tela não reprocessa os arquivos.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

# Tabela do código genético padrão (mRNA -> aminoácido, abreviação de 3 letras)
CODONS: dict[str, str] = {
    "UUU": "Phe", "UUC": "Phe", "UUA": "Leu", "UUG": "Leu",
    "CUU": "Leu", "CUC": "Leu", "CUA": "Leu", "CUG": "Leu",
    "AUU": "Ile", "AUC": "Ile", "AUA": "Ile", "AUG": "Met",
    "GUU": "Val", "GUC": "Val", "GUA": "Val", "GUG": "Val",
    "UCU": "Ser", "UCC": "Ser", "UCA": "Ser", "UCG": "Ser",
    "CCU": "Pro", "CCC": "Pro", "CCA": "Pro", "CCG": "Pro",
    "ACU": "Thr", "ACC": "Thr", "ACA": "Thr", "ACG": "Thr",
    "GCU": "Ala", "GCC": "Ala", "GCA": "Ala", "GCG": "Ala",
    "UAU": "Tyr", "UAC": "Tyr", "UAA": "Parada", "UAG": "Parada",
    "CAU": "His", "CAC": "His", "CAA": "Gln", "CAG": "Gln",
    "AAU": "Asn", "AAC": "Asn", "AAA": "Lys", "AAG": "Lys",
    "GAU": "Asp", "GAC": "Asp", "GAA": "Glu", "GAG": "Glu",
    "UGU": "Cys", "UGC": "Cys", "UGA": "Parada", "UGG": "Trp",
    "CGU": "Arg", "CGC": "Arg", "CGA": "Arg", "CGG": "Arg",
    "AGU": "Ser", "AGC": "Ser", "AGA": "Arg", "AGG": "Arg",
    "GGU": "Gly", "GGC": "Gly", "GGA": "Gly", "GGG": "Gly",
}

AMINOACIDO_DESCONHECIDO = "Xaa"  # códon com base ambígua (ex.: N)

_DNA_PARA_MRNA = str.maketrans("T", "U")
_COMPLEMENTO_DNA = str.maketrans("ATGC", "TACG")


@dataclass(frozen=True)
class RegistroFasta:
    cabecalho: str
    sequencia: str

    @property
    def identificador(self) -> str:
        return self.cabecalho.split(" ", 1)[0] if self.cabecalho else "sequência"


def ler_fasta(texto: str) -> list[RegistroFasta]:
    """Lê um texto FASTA/FNA e devolve todos os registros.

    Aceita letras minúsculas, quebras de linha Windows/Unix e texto sem
    cabeçalho (sequência "crua" digitada à mão).
    """
    registros: list[RegistroFasta] = []
    cabecalho: str | None = None
    partes: list[str] = []

    def fechar() -> None:
        seq = "".join(partes).upper()
        if seq:
            registros.append(RegistroFasta(cabecalho or "", seq))

    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha or linha.startswith(";"):
            continue
        if linha.startswith(">"):
            fechar()
            cabecalho, partes = linha[1:].strip(), []
        else:
            partes.append("".join(linha.split()))
    fechar()

    if not registros:
        raise ValueError("Nenhuma sequência encontrada no arquivo FASTA.")
    return registros


def transcrever(dna: str) -> str:
    """mRNA (5'→3') a partir da fita codificante: T → U.

    Os arquivos do NCBI trazem a fita codificante (senso), que tem a mesma
    sequência do mRNA trocando T por U.
    """
    return dna.translate(_DNA_PARA_MRNA)


def fita_molde(dna: str) -> str:
    """Fita molde de DNA (3'→5'), complementar à codificante.

    É a fita que a RNA polimerase lê; o mRNA é complementar a ela.
    """
    return dna.translate(_COMPLEMENTO_DNA)


def traduzir(mrna: str) -> list[str]:
    """Traduz o mRNA códon a códon, na fase de leitura 1 (a partir da 1ª base)."""
    fim = len(mrna) - len(mrna) % 3
    return [CODONS.get(mrna[i:i + 3], AMINOACIDO_DESCONHECIDO) for i in range(0, fim, 3)]


@dataclass(frozen=True)
class Analise:
    dna: str
    fita_molde: str
    mrna: str
    aminoacidos: tuple[str, ...]
    sobra: str  # bases que não completam um códon

    @property
    def proteina_texto(self) -> str:
        texto = " - ".join(self.aminoacidos)
        if self.sobra:
            texto += f"\n\n(Bases restantes que não formam códon: {self.sobra})"
        return texto


@lru_cache(maxsize=16)
def analisar(dna: str) -> Analise:
    mrna = transcrever(dna)
    sobra = mrna[len(mrna) - len(mrna) % 3:] if len(mrna) % 3 else ""
    return Analise(
        dna=dna,
        fita_molde=fita_molde(dna),
        mrna=mrna,
        aminoacidos=tuple(traduzir(mrna)),
        sobra=sobra,
    )


@dataclass(frozen=True)
class Comparacao:
    alinhamento: str
    iguais: int
    tamanho_a: int
    tamanho_b: int

    def porcentagem(self, tamanho: int) -> float:
        return round(self.iguais * 100 / tamanho, 2) if tamanho else 0.0

    def resumo(self, nome_a: str, nome_b: str, unidade: str) -> str:
        if self.tamanho_a == self.tamanho_b:
            tamanhos = f"As duas sequências têm o mesmo tamanho ({self.tamanho_a} {unidade})."
        else:
            maior, menor = (nome_a, nome_b) if self.tamanho_a > self.tamanho_b else (nome_b, nome_a)
            tamanhos = f"Maior: {maior}\nMenor: {menor}"
        return (
            "Porcentagem de semelhança (posição a posição):\n\n"
            f"{tamanhos}\n\n"
            f"{nome_a}: {self.tamanho_a} {unidade}\n"
            f"{nome_b}: {self.tamanho_b} {unidade}\n"
            f"Posições idênticas: {self.iguais}\n\n"
            f"Em relação ao {nome_a}: {self.porcentagem(self.tamanho_a)}%\n\n"
            f"Em relação ao {nome_b}: {self.porcentagem(self.tamanho_b)}%"
        )


def comparar(a, b) -> Comparacao:
    """Compara duas sequências posição a posição (sem gaps).

    Funciona com strings (DNA/RNA) e com sequências de aminoácidos.
    Posições iguais mantêm o símbolo; diferentes ou excedentes viram '-'.
    """
    simbolos = [x if x == y else "-" for x, y in zip(a, b)]
    iguais = sum(1 for s in simbolos if s != "-")
    excedente = abs(len(a) - len(b))
    if isinstance(a, str):
        alinhamento = "".join(simbolos) + "-" * excedente
    else:
        alinhamento = " - ".join(list(simbolos) + ["---"] * excedente)
    return Comparacao(alinhamento, iguais, len(a), len(b))


@lru_cache(maxsize=8)
def comparar_dna(a: str, b: str) -> Comparacao:
    return comparar(a, b)


@lru_cache(maxsize=8)
def comparar_rna(a: str, b: str) -> Comparacao:
    return comparar(analisar(a).mrna, analisar(b).mrna)


@lru_cache(maxsize=8)
def comparar_proteinas(a: str, b: str) -> Comparacao:
    return comparar(analisar(a).aminoacidos, analisar(b).aminoacidos)
