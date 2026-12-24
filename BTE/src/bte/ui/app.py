"""Estrutura do app: login, registro e a tela principal com navegação responsiva.

- Tela larga (computador/tablet): menu lateral fixo (NavigationRail).
- Tela estreita (celular): barra superior + menu deslizante (NavigationDrawer).
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import flet as ft

from .. import config
from ..estado import Estado
from . import estilo

LARGURA_MINIMA_MENU_FIXO = 900

PLATAFORMAS_DESKTOP = {ft.PagePlatform.WINDOWS, ft.PagePlatform.MACOS, ft.PagePlatform.LINUX}


class App:
    def __init__(self, page: ft.Page):
        self.page = page
        self.estado = Estado()
        self.indice_tela = 0
        self._largo: bool | None = None
        self._cache_telas: dict[int, ft.Control] = {}

        # Serviços (registrados uma única vez; antes um FilePicker novo era
        # criado a cada visita a uma tela).
        self.seletor_arquivos = ft.FilePicker()
        self.clipboard = ft.Clipboard()
        self.navegador = ft.UrlLauncher()

        page.title = "BTE - Biology To Education"
        page.fonts = {estilo.FONTE_MONO: "RobotoMono.ttf"}
        page.theme = estilo.tema()
        page.theme_mode = ft.ThemeMode.LIGHT
        page.bgcolor = ft.Colors.WHITE
        page.padding = 0
        page.on_resize = self._ao_redimensionar

        if self.desktop and page.window is not None:
            page.window.min_width = 420
            page.window.min_height = 600

    # ------------------------------------------------------------------ util
    @property
    def desktop(self) -> bool:
        return not self.page.web and self.page.platform in PLATAFORMAS_DESKTOP

    def avisar(self, mensagem: str, erro: bool = False) -> None:
        self.page.show_dialog(
            ft.SnackBar(
                ft.Text(mensagem),
                bgcolor=ft.Colors.RED_700 if erro else None,
                duration=3500 if erro else 2500,
            )
        )

    async def copiar(self, texto: str, descricao: str) -> None:
        await self.clipboard.set(texto)
        self.avisar(f"{descricao} copiado(a) para a área de transferência!")

    async def abrir_url(self, url: str) -> None:
        await self.navegador.launch_url(url)

    async def escolher_arquivo(self, extensoes: list[str] | None = None) -> tuple[str, bytes] | None:
        """Abre o seletor e devolve (nome, conteúdo) ou None se cancelado."""
        arquivos = await self.seletor_arquivos.pick_files(
            dialog_title="Escolha um arquivo",
            file_type=ft.FilePickerFileType.CUSTOM if extensoes else ft.FilePickerFileType.ANY,
            allowed_extensions=extensoes,
            with_data=self.page.web,  # na web não existe caminho local
            cancel_upload_on_window_blur=False,  # em PCs lentos, a escolha se perdia
        )
        if not arquivos:
            return None
        arquivo = arquivos[0]
        if (arquivo.size or 0) > config.TAMANHO_MAXIMO:
            self.avisar(f"Arquivo grande demais (máximo de {config.TAMANHO_MAXIMO // 1024**2} MB).", erro=True)
            return None
        if arquivo.bytes is not None:
            return arquivo.name, bytes(arquivo.bytes)
        if arquivo.path:
            return arquivo.name, await asyncio.to_thread(Path(arquivo.path).read_bytes)
        self.avisar("Não foi possível ler o arquivo escolhido.", erro=True)
        return None

    async def salvar_arquivo(self, nome: str, dados: bytes) -> None:
        """Pergunta onde salvar. Em Android/iOS/web o sistema grava os bytes."""
        caminho = await self.seletor_arquivos.save_file(
            dialog_title="Salvar arquivo", file_name=nome, src_bytes=dados
        )
        if self.page.web:
            self.avisar(f"{nome} foi enviado para a pasta de downloads do navegador.")
            return
        if not caminho:
            return  # usuário cancelou
        if self.desktop:
            await asyncio.to_thread(Path(caminho).write_bytes, dados)
        self.avisar(f"Arquivo salvo: {caminho}")

    # ----------------------------------------------------------- navegação
    def iniciar(self) -> None:
        self.mostrar_login()

    def _limpar(self) -> None:
        self.page.appbar = None
        self.page.drawer = None
        self.page.controls.clear()

    def mostrar_login(self) -> None:
        from .login import tela_login

        self._largo = None
        self._cache_telas.clear()
        self._limpar()
        self.page.add(tela_login(self))
        self.page.update()

    def mostrar_registro(self) -> None:
        from .login import tela_registro

        self._limpar()
        self.page.add(tela_registro(self))
        self.page.update()

    def entrar(self, usuario: dict | None) -> None:
        self.estado.usuario = usuario
        self.indice_tela = 0
        self._cache_telas.clear()
        self.mostrar_principal()

    def sair(self) -> None:
        self.estado.sair()
        self.mostrar_login()

    # Telas: (rótulo, ícone, função construtora)
    @property
    def telas(self):
        from . import telas

        return [
            ("Sequência", ft.Icons.HOME, telas.tela_sequencia),
            ("Transcrição", ft.Icons.CELL_TOWER, telas.tela_transcricao),
            ("Tradução", ft.Icons.TRANSLATE, telas.tela_traducao),
            ("Comparação", ft.Icons.PERCENT, telas.tela_comparacao),
            ("Arquivos", ft.Icons.ATTACH_FILE, telas.tela_arquivos),
            ("Database", ft.Icons.CLOUD_UPLOAD, telas.tela_banco),
            ("Pesquisar", ft.Icons.SCREEN_SEARCH_DESKTOP_OUTLINED, telas.tela_pesquisar),
        ]

    def invalidar_telas(self, manter_atual: bool = False) -> None:
        """Chamado quando os genes mudam (nomes nos botões precisam atualizar)."""
        atual = self._cache_telas.get(self.indice_tela)
        self._cache_telas.clear()
        if manter_atual and atual is not None:
            self._cache_telas[self.indice_tela] = atual

    def _conteudo(self) -> ft.Control:
        if self.indice_tela not in self._cache_telas:
            _, _, construtor = self.telas[self.indice_tela]
            self._cache_telas[self.indice_tela] = construtor(self)
        return self._cache_telas[self.indice_tela]

    def ir_para(self, indice: int) -> None:
        self.indice_tela = indice
        self.mostrar_principal()

    def _ao_navegar(self, e: ft.Event) -> None:
        indice = int(e.control.selected_index)
        if indice == len(self.telas):  # último item = Logout
            self.sair()
            return
        self.ir_para(indice)

    def _ao_redimensionar(self, e) -> None:
        if self._largo is None:  # tela de login/registro
            return
        largo = (e.width or 0) >= LARGURA_MINIMA_MENU_FIXO
        if largo != self._largo:
            self.mostrar_principal()

    def _destinos_rail(self):
        itens = [ft.NavigationRailDestination(icon=icone, label=rotulo) for rotulo, icone, _ in self.telas]
        itens.append(ft.NavigationRailDestination(icon=ft.Icons.LOGOUT, label="Logout"))
        return itens

    def _destinos_drawer(self):
        itens = [ft.NavigationDrawerDestination(icon=icone, label=rotulo) for rotulo, icone, _ in self.telas]
        itens.append(ft.NavigationDrawerDestination(icon=ft.Icons.LOGOUT, label="Logout"))
        return itens

    def mostrar_principal(self) -> None:
        largura = self.page.width or 1200
        self._largo = largura >= LARGURA_MINIMA_MENU_FIXO
        self._limpar()
        conteudo = ft.Container(content=self._conteudo(), expand=True, bgcolor=ft.Colors.WHITE)

        if self._largo:
            menu = ft.NavigationRail(
                selected_index=self.indice_tela,
                label_type=ft.NavigationRailLabelType.ALL,
                bgcolor=estilo.VERDE_MENU,
                indicator_color=ft.Colors.WHITE,
                min_width=110,
                leading=ft.Container(
                    ft.Image(src="logo_menu.png", width=96, height=96, fit=ft.BoxFit.CONTAIN),
                    padding=ft.Padding.only(top=10, bottom=10),
                ),
                trailing=ft.Text(f"v{config.VERSAO}", size=10, color=ft.Colors.BLACK_54),
                destinations=self._destinos_rail(),
                on_change=self._ao_navegar,
                scrollable=True,
            )
            self.page.add(
                ft.SafeArea(
                    expand=True,
                    content=ft.Row([menu, ft.VerticalDivider(width=1), conteudo], spacing=0, expand=True),
                )
            )
        else:
            self.page.drawer = ft.NavigationDrawer(
                selected_index=self.indice_tela,
                bgcolor=estilo.VERDE_MENU,
                controls=[
                    ft.Container(
                        ft.Image(src="logo_menu.png", width=110, height=110),
                        padding=20,
                    ),
                    *self._destinos_drawer(),
                ],
                on_change=self._ao_navegar_drawer,
            )
            self.page.appbar = ft.AppBar(
                title=ft.Text(self.telas[self.indice_tela][0], color=ft.Colors.BLACK),
                bgcolor=estilo.VERDE_MENU,
            )
            self.page.add(ft.SafeArea(expand=True, content=conteudo))
        self.page.update()

    async def _ao_navegar_drawer(self, e: ft.Event) -> None:
        await self.page.close_drawer()
        self._ao_navegar(e)
