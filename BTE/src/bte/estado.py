"""Estado da sessão: usuário logado e os dois genes em análise."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from . import algoritmo

PASTA_EXEMPLOS = Path(__file__).resolve().parent / "dados"


@dataclass
class Gene:
    nome: str
    registros: list[algoritmo.RegistroFasta]
    indice: int = 0

    @classmethod
    def de_texto(cls, nome: str, texto: str) -> "Gene":
        return cls(nome, algoritmo.ler_fasta(texto))

    @classmethod
    def de_arquivo(cls, caminho: Path | str) -> "Gene":
        caminho = Path(caminho)
        texto = caminho.read_text(encoding="utf-8", errors="replace")
        return cls.de_texto(caminho.name, texto)

    @property
    def registro(self) -> algoritmo.RegistroFasta:
        return self.registros[self.indice]

    @property
    def eh_proteina(self) -> bool:
        return self.registro.eh_proteina

    @property
    def sequencia(self) -> str:
        """Sequência como está no arquivo: bases ou aminoácidos (1 letra)."""
        return self.registro.sequencia

    @property
    def tamanho(self) -> str:
        return f"{len(self.sequencia)} {'aa' if self.eh_proteina else 'pb'}"

    @property
    def analise(self) -> algoritmo.Analise:
        if self.eh_proteina:
            raise ValueError("Um arquivo de proteína não pode ser transcrito nem traduzido.")
        return algoritmo.analisar(self.sequencia)

    @property
    def proteina(self) -> tuple[str, ...]:
        """Aminoácidos do arquivo de proteína ou da ORF do gene (vazio se não houver)."""
        if self.eh_proteina:
            return algoritmo.ler_proteina(self.sequencia)
        orf = self.analise.orf
        return orf.aminoacidos if orf else ()

    @property
    def rotulo(self) -> str:
        """Nome exibido nos botões: arquivo (+ registro, se houver vários)."""
        if len(self.registros) > 1:
            return f"{self.nome} [{self.indice + 1}/{len(self.registros)}]"
        return self.nome


@lru_cache(maxsize=None)
def _registros_exemplo(nome: str) -> tuple[algoritmo.RegistroFasta, ...]:
    # lidos uma vez só: na versão web, todas as sessões dividem estes textos
    return tuple(Gene.de_arquivo(PASTA_EXEMPLOS / nome).registros)


@dataclass
class Estado:
    usuario: dict | None = None
    genes: list[Gene] = field(default_factory=list)

    def __post_init__(self):
        if not self.genes:
            self.genes = [
                Gene(nome, list(_registros_exemplo(nome)))
                for nome in ("tumorNecrosis.fna", "tumorProtein.fna")
            ]

    @property
    def logado(self) -> bool:
        return self.usuario is not None

    @property
    def a(self) -> Gene:
        return self.genes[0]

    @property
    def b(self) -> Gene:
        return self.genes[1]

    def sair(self) -> None:
        self.usuario = None
