"""BioToEducation (BTE) - ponto de entrada.

Rodar em desenvolvimento:   flet run            (dentro da pasta BTE)
Gerar executável/app:       flet build windows | apk | aab | ipa | macos | linux
"""

from pathlib import Path

import flet as ft

from bte.ui.app import App

# Caminho absoluto: funciona com `flet run`, `python main.py` de qualquer pasta
# e dentro do executável gerado pelo `flet pack` (PyInstaller).
PASTA_ASSETS = str(Path(__file__).resolve().parent / "assets")


def main(page: ft.Page) -> None:
    App(page).iniciar()


if __name__ == "__main__":
    ft.run(main, assets_dir=PASTA_ASSETS)
