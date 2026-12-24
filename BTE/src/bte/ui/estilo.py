"""Cores e componentes reutilizados por todas as telas (identidade visual do BTE)."""

from __future__ import annotations

import flet as ft

VERDE_MENU = "#A1FF0A"
VERDE_LOGO = "#7CC649"
VERDE_BOTAO = "#83C852"
VERDE_CAIXA = "#B5E995"
AZUL_CABECALHO = "#59C9E995"
CINZA_CAMPO = "#D9D9D9"

# Todas as letras com a mesma largura: necessário para alinhar sequências.
FONTE_MONO = "RobotoMono"
TAMANHO_MONO = 13
LARGURA_LETRA = TAMANHO_MONO * 0.6

# Textos gigantes travam a renderização; o botão "Copiar" sempre copia tudo.
LIMITE_EXIBICAO = 150_000


def tema() -> ft.Theme:
    return ft.Theme(
        color_scheme_seed=VERDE_LOGO,
        scrollbar_theme=ft.ScrollbarTheme(
            thumb_visibility=True,
            thickness=10,
            radius=5,
            thumb_color=ft.Colors.BLACK_26,
        ),
    )


def botao(texto: str, on_click=None, icone=None, largura: float | None = None, **kwargs) -> ft.Button:
    return ft.Button(
        content=texto,
        icon=icone,
        on_click=on_click,
        bgcolor=ft.Colors.WHITE,
        color=ft.Colors.BLACK,
        icon_color=ft.Colors.BLACK,
        width=largura,
        style=ft.ButtonStyle(
            side=ft.BorderSide(1, ft.Colors.BLACK),
            shape=ft.RoundedRectangleBorder(radius=8),
        ),
        **kwargs,
    )


def botao_principal(texto: str, on_click=None, largura: float | None = None, **kwargs) -> ft.Button:
    return ft.Button(
        content=texto,
        on_click=on_click,
        bgcolor=VERDE_BOTAO,
        color=ft.Colors.BLACK,
        width=largura,
        style=ft.ButtonStyle(side=ft.BorderSide(1, ft.Colors.BLACK)),
        **kwargs,
    )


def campo(rotulo: str, senha: bool = False, **kwargs) -> ft.TextField:
    return ft.TextField(
        label=rotulo,
        password=senha,
        can_reveal_password=senha,
        filled=True,
        fill_color=CINZA_CAMPO,
        color=ft.Colors.BLACK,
        border=ft.InputBorder.UNDERLINE,
        border_color=ft.Colors.GREEN,
        focused_border_color=ft.Colors.GREEN,
        label_style=ft.TextStyle(color=ft.Colors.BLACK),
        **kwargs,
    )


def titulo(texto: str) -> ft.Text:
    return ft.Text(texto, size=20, weight=ft.FontWeight.W_600, italic=True, color=ft.Colors.BLACK)


def cabecalho(titulo_texto: str, *controles: ft.Control) -> ft.Container:
    """Faixa azul do topo de cada tela, com os botões de ação."""
    return ft.Container(
        bgcolor=AZUL_CABECALHO,
        padding=ft.Padding.symmetric(horizontal=20, vertical=14),
        border=ft.Border.only(bottom=ft.BorderSide(1, ft.Colors.BLACK)),
        content=ft.Column(
            [
                ft.Text(titulo_texto, size=20, weight=ft.FontWeight.W_600, color=ft.Colors.BLACK),
                ft.Row(list(controles), wrap=True, spacing=10, run_spacing=8),
            ],
            spacing=10,
        ),
    )


class CaixaTexto(ft.Container):
    """Caixa verde rolável que mostra sequências longas (texto selecionável)."""

    def __init__(self, texto_inicial: str = "", **kwargs):
        self.texto = ft.Text(
            texto_inicial,
            color=ft.Colors.BLACK,
            size=TAMANHO_MONO,
            weight=ft.FontWeight.BOLD,
            selectable=True,
            font_family=FONTE_MONO,
        )
        kwargs.setdefault("expand", True)
        super().__init__(
            bgcolor=VERDE_CAIXA,
            border=ft.Border.all(1, ft.Colors.BLACK),
            border_radius=20,
            padding=20,
            content=ft.Column([self.texto], scroll=ft.ScrollMode.AUTO, expand=True),
            **kwargs,
        )

    def mostrar(self, valor: str) -> None:
        if len(valor) > LIMITE_EXIBICAO:
            valor = (
                valor[:LIMITE_EXIBICAO]
                + f"\n\n… exibindo {LIMITE_EXIBICAO:,} de {len(valor):,} caracteres. "
                "Use o botão Copiar para obter o conteúdo completo.".replace(",", ".")
            )
        self.texto.value = valor
        self.update()


def corpo(*controles: ft.Control) -> ft.Container:
    """Área branca abaixo do cabeçalho."""
    return ft.Container(
        padding=20,
        expand=True,
        content=ft.Column(
            list(controles), expand=True, spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
    )
