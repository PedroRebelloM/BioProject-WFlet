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
PARADA = "Parada"

# Código de 1 letra (usado nos arquivos FASTA de proteína) -> 3 letras
AMINOACIDOS: dict[str, str] = {
    "A": "Ala", "R": "Arg", "N": "Asn", "D": "Asp", "C": "Cys",
    "Q": "Gln", "E": "Glu", "G": "Gly", "H": "His", "I": "Ile",
    "L": "Leu", "K": "Lys", "M": "Met", "F": "Phe", "P": "Pro",
    "S": "Ser", "T": "Thr", "W": "Trp", "Y": "Tyr", "V": "Val",
    "U": "Sec", "O": "Pyl", "B": "Asx", "Z": "Glx", "J": "Xle",
    "X": AMINOACIDO_DESCONHECIDO,
}

# Letras que existem em proteínas, mas não no código IUPAC de DNA/RNA
_SO_PROTEINA = frozenset("EFILPQXZJO*")
# Códigos de acesso do RefSeq (https://www.ncbi.nlm.nih.gov/books/NBK21091/)
_ACESSO_PROTEINA = ("NP_", "XP_", "YP_", "WP_", "AP_")
_ACESSO_GENOMICO = ("NC_", "NG_", "NT_", "NW_", "NZ_", "AC_")

_DNA_PARA_MRNA = str.maketrans("T", "U")
_COMPLEMENTO_DNA = str.maketrans("ATGC", "TACG")


@dataclass(frozen=True)
class RegistroFasta:
    cabecalho: str
    sequencia: str

    @property
    def identificador(self) -> str:
        return self.cabecalho.split(" ", 1)[0] if self.cabecalho else "sequência"

    @property
    def eh_proteina(self) -> bool:
        """A sequência é de aminoácidos (e não de bases de DNA/RNA)?"""
        return self.identificador.startswith(_ACESSO_PROTEINA) or not _SO_PROTEINA.isdisjoint(self.sequencia)

    @property
    def eh_genomico(self) -> bool:
        """DNA genômico do RefSeq: em eucariotos, costuma conter íntrons."""
        return self.identificador.startswith(_ACESSO_GENOMICO)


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


def ler_proteina(sequencia: str) -> tuple[str, ...]:
    """Converte uma sequência de 1 letra (.faa) nas abreviações de 3 letras."""
    limpa = sequencia.upper().replace("-", "").rstrip("*")
    return tuple(PARADA if c == "*" else AMINOACIDOS.get(c, AMINOACIDO_DESCONHECIDO) for c in limpa)


@dataclass(frozen=True)
class Orf:
    """Fase aberta de leitura: do códon de início (AUG) até a parada."""

    inicio: int  # posição da 1ª base do AUG no mRNA (começa em 0)
    fim: int  # posição logo após a última base (inclui o códon de parada)
    aminoacidos: tuple[str, ...]  # sem a parada
    completa: bool  # False = a sequência acabou antes de um códon de parada

    @property
    def fase(self) -> int:
        return self.inicio % 3 + 1


def encontrar_orf(mrna: str) -> Orf | None:
    """Maior ORF nas 3 fases de leitura da fita codificante.

    Uma ORF completa (com parada) tem preferência; uma incompleta só é usada
    se não houver nenhuma completa. Empate: vale a que começa antes.
    """
    melhor: tuple[bool, int, int] | None = None  # (completa, códons, -início)
    for fase in range(3):
        inicio = None
        fim = len(mrna) - (len(mrna) - fase) % 3
        for i in range(fase, fim, 3):
            codon = mrna[i:i + 3]
            if inicio is None:
                if codon == "AUG":
                    inicio = i
            elif CODONS.get(codon) == PARADA:
                candidata = (True, (i - inicio) // 3, -inicio)
                melhor = max(melhor, candidata) if melhor else candidata
                inicio = None
        if inicio is not None:
            candidata = (False, (fim - inicio) // 3, -inicio)
            melhor = max(melhor, candidata) if melhor else candidata
    if melhor is None:
        return None
    completa, codons, inicio = melhor[0], melhor[1], -melhor[2]
    fim = inicio + codons * 3
    return Orf(inicio, fim + 3 if completa else fim, tuple(traduzir(mrna[inicio:fim])), completa)


@dataclass(frozen=True)
class Analise:
    dna: str
    fita_molde: str
    mrna: str
    aminoacidos: tuple[str, ...]
    sobra: str  # bases que não completam um códon
    orf: Orf | None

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
        orf=encontrar_orf(mrna),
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


# ------------------------------------------------- alinhamento com lacunas
# Memória usada ≈ LIMITE/4 bytes. Cobre dois genes de ~14 mil bases.
LIMITE_ALINHAMENTO = 200_000_000


class SequenciaGrandeDemais(ValueError):
    pass


@dataclass(frozen=True)
class Alinhamento:
    """Duas sequências alinhadas; None marca uma lacuna."""

    a: tuple[str | None, ...]
    b: tuple[str | None, ...]
    iguais: int
    trocas: int
    lacunas: int

    @property
    def colunas(self) -> int:
        return len(self.a)

    @property
    def identidade(self) -> float:
        return round(self.iguais * 100 / self.colunas, 2) if self.colunas else 0.0

    @property
    def tamanhos_distantes(self) -> bool:
        """Uma sequência tem mais que o dobro do tamanho da outra?"""
        tamanhos = (self.colunas - self.a.count(None), self.colunas - self.b.count(None))
        return max(tamanhos) > 2 * min(tamanhos)

    def em_blocos(self, largura: int = 60) -> str:
        """Texto em blocos: A, linha de '|' onde são iguais, B e as posições."""
        simbolo = max((len(x) for x in self.a + self.b if x), default=1)
        separador = " " if simbolo > 1 else ""
        por_linha = max(1, largura // (simbolo + len(separador)))
        margem = len(str(self.colunas))
        lacuna = "-" * simbolo
        pos_a = pos_b = 0
        blocos = []
        for i in range(0, self.colunas, por_linha):
            la, lb = self.a[i:i + por_linha], self.b[i:i + por_linha]
            marcas = separador.join(("|" if x == y else " ") * simbolo for x, y in zip(la, lb))
            na, nb = len(la) - la.count(None), len(lb) - lb.count(None)
            # linha só de lacunas não tem posição para mostrar
            ia, ib = (str(pos_a + 1) if na else ""), (str(pos_b + 1) if nb else "")
            blocos.append(
                f"A {ia:>{margem}} {separador.join(x or lacuna for x in la)}\n"
                f"  {'':>{margem}} {marcas}".rstrip() + "\n"
                f"B {ib:>{margem}} {separador.join(x or lacuna for x in lb)}"
            )
            pos_a += na
            pos_b += nb
        return "\n\n".join(blocos)

    def resumo(self, nome_a: str, nome_b: str, unidade: str) -> str:
        tam_a = self.colunas - self.a.count(None)
        tam_b = self.colunas - self.b.count(None)
        texto = (
            f"Identidade: {self.identidade}%\n"
            "(posições iguais ÷ tamanho do alinhamento)\n\n"
            f"A = {nome_a}: {tam_a} {unidade}\n"
            f"B = {nome_b}: {tam_b} {unidade}\n\n"
            f"Tamanho do alinhamento: {self.colunas}\n"
            f"Iguais: {self.iguais}\n"
            f"Trocas: {self.trocas}\n"
            f"Lacunas: {self.lacunas}"
        )
        if self.tamanhos_distantes:
            texto += "\n\nAtenção: os tamanhos são muito diferentes, então o alinhamento tem muitas lacunas."
        return texto


def alinhar(a, b) -> Alinhamento:
    """Alinhamento global ótimo (Needleman-Wunsch: igual 0, troca -1, lacuna -1).

    A matriz é calculada uma linha inteira por vez com operações de bits em
    inteiros grandes (algoritmo de Myers/Hyyrö). O resultado é o mesmo da
    matriz clássica, mas rápido o bastante para genes inteiros em Python puro.
    """
    m, n = len(a), len(b)
    if m * n > LIMITE_ALINHAMENTO:
        raise SequenciaGrandeDemais("Sequências grandes demais para o alinhamento com lacunas.")

    mascara = (1 << m) - 1
    posicoes: dict[str, int] = {}
    for simbolo in set(a):
        posicoes[simbolo] = int("".join("1" if x == simbolo else "0" for x in reversed(a)), 2)

    # sobe[j], bit i: D[i+1][j+1] = D[i][j+1] + 1; desce[j]: ... - 1
    sobe, desce = [], []
    vp, vn = mascara, 0
    for simbolo in b:
        pm = posicoes.get(simbolo, 0)
        d0 = ((((pm & vp) + vp) ^ vp) | pm | vn) & mascara
        hp = vn | (mascara & ~(d0 | vp))
        hn = d0 & vp
        hp = (hp << 1 | 1) & mascara
        hn = hn << 1 & mascara
        vp = hn | (mascara & ~(d0 | hp))
        vn = hp & d0
        sobe.append(vp)
        desce.append(vn)

    # caminho de volta, do fim para o começo
    linha_a: list[str | None] = []
    linha_b: list[str | None] = []
    i, j = m, n
    while i or j:
        if j == 0 or (i and sobe[j - 1] >> (i - 1) & 1):
            i -= 1
            linha_a.append(a[i])
            linha_b.append(None)
        elif i == 0 or (j > 1 and desce[j - 2] >> (i - 1) & 1):
            j -= 1
            linha_a.append(None)
            linha_b.append(b[j])
        else:
            i -= 1
            j -= 1
            linha_a.append(a[i])
            linha_b.append(b[j])
    linha_a.reverse()
    linha_b.reverse()
    iguais = sum(x == y for x, y in zip(linha_a, linha_b))
    lacunas = linha_a.count(None) + linha_b.count(None)
    return Alinhamento(tuple(linha_a), tuple(linha_b), iguais, len(linha_a) - iguais - lacunas, lacunas)


@lru_cache(maxsize=8)
def comparar_em_cache(a, b) -> Comparacao:
    return comparar(a, b)


@lru_cache(maxsize=8)
def alinhar_em_cache(a, b) -> Alinhamento:
    return alinhar(a, b)
