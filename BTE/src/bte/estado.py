"""Estado da sessão: usuário logado e os dois genes em análise."""

from __future__ import annotations

from dataclasses import dataclass, field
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
    def dna(self) -> str:
        return self.registro.sequencia

    @property
    def analise(self) -> algoritmo.Analise:
        return algoritmo.analisar(self.dna)

    @property
    def rotulo(self) -> str:
        """Nome exibido nos botões: arquivo (+ registro, se houver vários)."""
        if len(self.registros) > 1:
            return f"{self.nome} [{self.indice + 1}/{len(self.registros)}]"
        return self.nome


@dataclass
class Estado:
    usuario: dict | None = None
    genes: list[Gene] = field(default_factory=list)

    def __post_init__(self):
        if not self.genes:
            self.genes = [
                Gene.de_arquivo(PASTA_EXEMPLOS / "tumorNecrosis.fna"),
                Gene.de_arquivo(PASTA_EXEMPLOS / "tumorProtein.fna"),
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
