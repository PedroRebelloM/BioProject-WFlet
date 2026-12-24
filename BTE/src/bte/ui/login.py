"""Telas de login e de criação de conta."""

from __future__ import annotations

import asyncio

import flet as ft

from .. import database
from . import estilo


def _moldura(app, formulario: ft.Control, altura: int) -> ft.Control:
    """Logo verde à esquerda + formulário à direita (só formulário no celular)."""
    largo = (app.page.width or 800) >= 700
    painel_logo = ft.Container(
        content=ft.Image(src="logo_login.png", width=220, fit=ft.BoxFit.CONTAIN),
        bgcolor=estilo.VERDE_LOGO,
        border_radius=ft.BorderRadius(20, 0, 20, 0),
        width=300,
        height=altura,
        alignment=ft.Alignment.CENTER,
        visible=largo,
    )
    painel_form = ft.Container(
        content=formulario,
        bgcolor=ft.Colors.WHITE,
        width=350,
        height=altura if largo else None,
        border_radius=ft.BorderRadius(0, 20, 0, 20) if largo else 20,
        border=None if largo else ft.Border.all(1, ft.Colors.BLACK_12),
        padding=30,
    )
    return ft.SafeArea(
        expand=True,
        content=ft.Container(
            expand=True,
            alignment=ft.Alignment.CENTER,
            content=ft.Column(
                [ft.Row([painel_logo, painel_form], spacing=0, alignment=ft.MainAxisAlignment.CENTER)],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                scroll=ft.ScrollMode.AUTO,
            ),
        ),
    )


def tela_login(app) -> ft.Control:
    email = estilo.campo("Email", keyboard_type=ft.KeyboardType.EMAIL, autofocus=True, width=260)
    senha = estilo.campo("Senha", senha=True, width=260)
    mensagem = ft.Text(color=ft.Colors.RED_700, text_align=ft.TextAlign.CENTER, width=260)
    carregando = ft.ProgressRing(width=22, height=22, visible=False)

    async def entrar(_=None):
        mensagem.value = ""
        carregando.visible = True
        botao_entrar.disabled = True
        app.page.update()
        try:
            usuario = await asyncio.to_thread(database.autenticar, email.value, senha.value)
        except database.ErroBanco as erro:
            mensagem.value = str(erro)
            usuario = None
        finally:
            carregando.visible = False
            botao_entrar.disabled = False
        if usuario:
            app.entrar(usuario)
            return
        if not mensagem.value:
            mensagem.value = "Email e/ou senha incorretos. Verifique ou crie sua conta."
        app.page.update()

    senha.on_submit = entrar
    botao_entrar = estilo.botao_principal("Entrar", on_click=entrar, largura=260)

    formulario = ft.Column(
        [
            ft.Text("Bem-vindo ao BTE", size=22, weight=ft.FontWeight.BOLD, color=ft.Colors.BLACK),
            email,
            senha,
            ft.Row([botao_entrar], alignment=ft.MainAxisAlignment.CENTER),
            carregando,
            mensagem,
            ft.TextButton(
                "Não possui conta? Crie aqui",
                on_click=lambda _: app.mostrar_registro(),
                style=ft.ButtonStyle(color=ft.Colors.BLACK),
            ),
            ft.TextButton(
                "Usar sem conta" if app.page.web else "Usar sem conta (modo offline)",
                icon=ft.Icons.NO_ACCOUNTS if app.page.web else ft.Icons.WIFI_OFF,
                on_click=lambda _: app.entrar(None),
                style=ft.ButtonStyle(color=ft.Colors.BLACK_54),
                tooltip="Transcrição, tradução, comparação e pesquisa funcionam sem conta. "
                "Só o envio de arquivos para o banco exige login.",
            ),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=14,
    )
    return _moldura(app, formulario, 520)


def tela_registro(app) -> ft.Control:
    nome = estilo.campo("Nome", width=260, autofocus=True)
    instituicao = estilo.campo("Instituição", width=260)
    cargo = estilo.campo("Cargo na instituição", width=260)
    email = estilo.campo("Email", keyboard_type=ft.KeyboardType.EMAIL, width=260)
    senha = estilo.campo("Senha (mín. 6 caracteres)", senha=True, width=260)
    confirmar = estilo.campo("Repita sua senha", senha=True, width=260)
    mensagem = ft.Text(color=ft.Colors.BLACK, text_align=ft.TextAlign.CENTER, width=260)
    carregando = ft.ProgressRing(width=22, height=22, visible=False)

    async def registrar(_=None):
        if senha.value != confirmar.value:
            mensagem.value, mensagem.color = "As senhas não conferem.", ft.Colors.RED_700
            app.page.update()
            return
        carregando.visible = True
        botao_registrar.disabled = True
        app.page.update()
        try:
            await asyncio.to_thread(
                database.registrar_usuario,
                nome.value, instituicao.value, cargo.value, email.value, senha.value,
            )
            mensagem.value, mensagem.color = "Conta criada! Volte ao login para entrar.", ft.Colors.GREEN_800
            for campo in (nome, instituicao, cargo, email, senha, confirmar):
                campo.value = ""
        except database.ErroBanco as erro:
            mensagem.value, mensagem.color = str(erro), ft.Colors.RED_700
        finally:
            carregando.visible = False
            botao_registrar.disabled = False
        app.page.update()

    confirmar.on_submit = registrar
    botao_registrar = estilo.botao_principal("Registrar", on_click=registrar, largura=260)

    formulario = ft.Column(
        [
            nome, instituicao, cargo, email, senha, confirmar,
            botao_registrar,
            estilo.botao_principal("Retornar ao login", on_click=lambda _: app.mostrar_login(), largura=260),
            carregando,
            mensagem,
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
    )
    return _moldura(app, formulario, 640)
