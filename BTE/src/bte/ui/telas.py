"""Telas da área principal (menu lateral / gaveta)."""

from __future__ import annotations

import asyncio

import flet as ft

from .. import database, ncbi
from ..algoritmo import PARADA, SequenciaGrandeDemais, alinhar_em_cache, comparar_em_cache
from ..estado import Gene
from . import estilo

DICA = "Escolha um dos genes acima para ver o resultado."


# --------------------------------------------------------------- genes A/B
def _tela_por_gene(app, titulo_corpo: str, gerar_texto, gerar_copia, nome_copia: str) -> ft.Control:
    """Modelo das telas Sequência/Transcrição/Tradução: um botão por gene + copiar."""
    caixa = estilo.CaixaTexto(DICA)

    def mostrar(gene: Gene):
        caixa.mostrar(gerar_texto(gene))

    def copiar(gene: Gene):
        async def acao(_):
            conteudo = gerar_copia(gene)
            if conteudo:
                await app.copiar(conteudo, f"{nome_copia} de {gene.nome}")
            else:
                app.avisar(f"{gene.nome} não tem {nome_copia} para copiar.", erro=True)
        return acao

    botoes = []
    for gene in app.estado.genes:
        botoes.append(estilo.botao(gene.rotulo, on_click=lambda _, g=gene: mostrar(g), icone=ft.Icons.BIOTECH))
    for gene in app.estado.genes:
        botoes.append(estilo.botao(f"Copiar {gene.nome}", on_click=copiar(gene), icone=ft.Icons.CONTENT_COPY))

    return ft.Column(
        [estilo.cabecalho("Meus Genes", *botoes), estilo.corpo(estilo.titulo(titulo_corpo), caixa)],
        spacing=0,
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )


def tela_sequencia(app) -> ft.Control:
    def texto(g: Gene) -> str:
        tipo = "Proteína (aminoácidos, código de 1 letra)" if g.eh_proteina else "DNA, fita codificante (5'→3')"
        return f"{tipo}\n\n>{g.registro.cabecalho}\n\n{g.sequencia}"

    return _tela_por_gene(app, "Sequenciamento", texto, lambda g: g.sequencia, "Sequência")


def tela_transcricao(app) -> ft.Control:
    def texto(g: Gene) -> str:
        if g.eh_proteina:
            return (
                f"{g.rotulo} é um arquivo de proteína.\n\n"
                "A transcrição só existe para DNA. Não dá para voltar da proteína ao gene original, "
                "porque vários códons diferentes produzem o mesmo aminoácido."
            )
        a = g.analise
        return (
            "mRNA (5'→3') — mesma sequência da fita codificante trocando T por U. "
            "É este RNA que vai para a tradução:\n\n"
            f"{a.mrna}\n\n"
            "Fita molde de DNA (3'→5') — complementar à fita codificante. "
            "É a fita que a RNA polimerase lê para produzir o mRNA:\n\n"
            f"{a.fita_molde}"
        )

    return _tela_por_gene(
        app, "Sequenciamento Transcrito", texto, lambda g: "" if g.eh_proteina else g.analise.mrna, "mRNA"
    )


AVISO_INTRONS = (
    "ATENÇÃO: este arquivo é DNA genômico, que em eucariotos costuma ter íntrons. A célula remove os "
    "íntrons antes da tradução e o app não, então esta provavelmente NÃO é a proteína real do gene. "
    "Para vê-la, use o mRNA (códigos NM_ no NCBI) ou a sequência codificante (CDS)."
)


def tela_traducao(app) -> ft.Control:
    def texto(g: Gene) -> str:
        if g.eh_proteina:
            return (
                f"Este arquivo já é uma proteína, com {len(g.proteina)} aminoácidos:\n\n"
                + " - ".join(g.proteina)
            )
        a = g.analise
        partes = []
        if a.orf is None:
            partes.append("Nenhum códon de início (AUG) encontrado, então não há proteína para mostrar.")
        else:
            parada = (
                f"e termina na parada {a.mrna[a.orf.fim - 3:a.orf.fim]}"
                if a.orf.completa
                else "e a sequência acaba antes de um códon de parada (proteína incompleta)"
            )
            partes.append(
                f"PROTEÍNA ENCONTRADA: {len(a.orf.aminoacidos)} aminoácidos\n"
                f"Maior trecho que começa em AUG {parada} "
                f"(bases {a.orf.inicio + 1} a {a.orf.fim}, fase de leitura {a.orf.fase})."
            )
            if g.registro.eh_genomico:
                partes.append(AVISO_INTRONS)
            partes.append(" - ".join(a.orf.aminoacidos))
        partes.append(
            f"TRADUÇÃO DIRETA: {len(a.aminoacidos)} códons lidos a partir da 1ª base, "
            "sem procurar o início nem parar nos códons de parada:"
        )
        partes.append(a.proteina_texto)
        return "\n\n".join(partes)

    return _tela_por_gene(app, "Proteínas", texto, lambda g: " - ".join(g.proteina), "Proteína")


# -------------------------------------------------------------- comparação
def tela_comparacao(app) -> ft.Control:
    alinhamento = estilo.CaixaTexto(
        "Escolha DNA, RNA ou Proteínas para comparar os dois genes.", height=420, expand=False,
        col={"xs": 12, "md": 8},
    )
    resumo = estilo.CaixaTexto("", height=420, expand=False, col={"xs": 12, "md": 4})
    atual = {"texto": "", "tipo": None}
    a, b = app.estado.a, app.estado.b

    def letras_por_linha() -> int:
        """Quantas letras cabem na caixa sem quebrar a linha."""
        largura = app.page.width or 1200
        if largura >= 900:
            largura -= 112  # menu lateral
        largura -= 40  # margens do corpo
        if (app.page.width or 1200) >= 768:
            largura = (largura - 16) * 8 / 12
        # 42 = margens da caixa; 10 = "A 12345 " no começo da linha
        return max(16, min(100, int((largura - 42) / estilo.LARGURA_LETRA) - 10))

    def sequencias(tipo: str):
        if tipo == "Proteínas":
            for gene in (a, b):
                if not gene.proteina:
                    raise ValueError(f"{gene.rotulo} não tem um códon de início (AUG), então não há proteína.")
            return a.proteina, b.proteina
        for gene in (a, b):
            if gene.eh_proteina:
                raise ValueError(f"{gene.rotulo} é um arquivo de proteína. Use a comparação de Proteínas.")
        if tipo == "RNA":
            return a.analise.mrna, b.analise.mrna
        return a.sequencia, b.sequencia

    def comparar(tipo: str):
        unidade = "aminoácidos" if tipo == "Proteínas" else "bases"
        try:
            seq_a, seq_b = sequencias(tipo)
        except ValueError as erro:
            app.avisar(str(erro), erro=True)
            return
        atual["tipo"] = tipo

        nota = ""
        resultado = None
        if com_lacunas.value:
            try:
                resultado = alinhar_em_cache(seq_a, seq_b)
            except SequenciaGrandeDemais as erro:
                nota = f"{erro} Mostrando a comparação posição a posição.\n\n"

        if resultado:
            texto = resultado.em_blocos(letras_por_linha())
            explicacao = f"Alinhamento de {tipo} ('|' = igual; '-' = lacuna):"
            texto_resumo = resultado.resumo(a.nome, b.nome, unidade)
            if tipo != "Proteínas" and not resultado.tamanhos_distantes:
                texto_resumo += (
                    "\n\nComo só existem 4 bases, até sequências sem parentesco "
                    "costumam ter cerca de metade das posições iguais."
                )
        else:
            posicional = comparar_em_cache(seq_a, seq_b)
            texto = posicional.alinhamento
            explicacao = nota + f"Comparação de {tipo} (símbolo = igual na mesma posição; '-' = diferente):"
            texto_resumo = posicional.resumo(a.nome, b.nome, unidade)

        if tipo == "Proteínas" and any(not g.eh_proteina and g.registro.eh_genomico for g in (a, b)):
            texto_resumo += "\n\n" + AVISO_INTRONS
        atual["texto"] = texto
        alinhamento.mostrar(f"{explicacao}\n\n{texto}")
        resumo.mostrar(f"{tipo}\n\n{texto_resumo}")

    def trocar_modo(_):
        if atual["tipo"]:
            comparar(atual["tipo"])

    com_lacunas = ft.Switch(
        label="Alinhar com lacunas",
        value=True,
        on_change=trocar_modo,
        label_text_style=ft.TextStyle(color=ft.Colors.BLACK),
        tooltip="Desligado: compara cada posição sem abrir lacunas",
    )

    async def copiar(_):
        if atual["texto"]:
            await app.copiar(atual["texto"], "Alinhamento")
        else:
            app.avisar("Faça uma comparação primeiro.")

    return ft.Column(
        [
            estilo.cabecalho(
                f"Comparar {a.rotulo} × {b.rotulo}",
                estilo.botao("DNA", on_click=lambda _: comparar("DNA"), largura=140),
                estilo.botao("RNA", on_click=lambda _: comparar("RNA"), largura=140),
                estilo.botao("Proteínas", on_click=lambda _: comparar("Proteínas"), largura=140),
                estilo.botao("Copiar alinhamento", on_click=copiar, icone=ft.Icons.CONTENT_COPY),
                com_lacunas,
            ),
            ft.Container(
                padding=20,
                expand=True,
                content=ft.Column(
                    [estilo.titulo("Dados:"), ft.ResponsiveRow([alinhamento, resumo], spacing=16, run_spacing=16)],
                    scroll=ft.ScrollMode.AUTO,
                    expand=True,
                ),
            ),
        ],
        spacing=0,
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )


# ---------------------------------------------------------------- arquivos
def _descrever(gene: Gene, letra: str) -> str:
    texto = (
        f"Gene {letra}: {gene.nome}\n"
        f"Registro: {gene.indice + 1} de {len(gene.registros)}\n"
        f"Cabeçalho: {gene.registro.cabecalho or '(sem cabeçalho)'}\n"
    )
    if gene.eh_proteina:
        return texto + f"Tipo: proteína\nTamanho: {len(gene.proteina)} aminoácidos"
    a = gene.analise
    dna = gene.sequencia
    gc = (dna.count("G") + dna.count("C")) * 100 / len(dna) if dna else 0
    return texto + (
        "Tipo: DNA/RNA\n"
        f"Tamanho: {len(dna)} bases\n"
        f"Conteúdo GC: {gc:.2f}%\n"
        f"Códons: {len(a.aminoacidos)} (códons de parada: {a.aminoacidos.count(PARADA)})\n"
        f"Proteína encontrada: {f'{len(gene.proteina)} aminoácidos' if gene.proteina else 'nenhuma'}"
    )


def tela_arquivos(app) -> ft.Control:
    caixa = estilo.CaixaTexto(
        "\n\n".join(_descrever(g, l) for g, l in zip(app.estado.genes, "AB"))
        + "\n\nFormatos aceitos: .fasta, .fna, .ffn, .fa, .faa (proteína) e .txt, com texto FASTA."
    )

    def trocar(posicao: int, gene: Gene):
        app.estado.genes[posicao] = gene
        app.invalidar_telas()
        app.mostrar_principal()

    def escolher(posicao: int):
        async def acao(_):
            escolhido = await app.escolher_arquivo(["fasta", "fna", "fa", "ffn", "faa", "txt"])
            if not escolhido:
                return
            nome, dados = escolhido
            try:
                gene = await asyncio.to_thread(Gene.de_texto, nome, dados.decode("utf-8", errors="replace"))
            except ValueError as erro:
                app.avisar(f"{nome}: {erro}", erro=True)
                return
            trocar(posicao, gene)
            app.avisar(f"Gene {'AB'[posicao]} agora é {nome}")
        return acao

    def seletor_registro(posicao: int, gene: Gene) -> ft.Control:
        def mudar(e):
            novo = Gene(gene.nome, gene.registros, int(e.control.value))
            trocar(posicao, novo)

        return ft.Dropdown(
            label=f"Registro do gene {'AB'[posicao]}",
            value=str(gene.indice),
            width=330,
            options=[
                ft.DropdownOption(key=str(i), text=f"{i + 1}: {r.identificador} ({len(r.sequencia)} {'aa' if r.eh_proteina else 'pb'})")
                for i, r in enumerate(gene.registros)
            ],
            on_select=mudar,
            visible=len(gene.registros) > 1,
        )

    def restaurar(_):
        from ..estado import Estado

        app.estado.genes = Estado().genes
        app.invalidar_telas()
        app.mostrar_principal()
        app.avisar("Genes de exemplo restaurados.")

    return ft.Column(
        [
            estilo.cabecalho(
                "Informações",
                estilo.botao("Escolher primeiro arquivo", on_click=escolher(0), icone=ft.Icons.FOLDER_OPEN),
                estilo.botao("Escolher segundo arquivo", on_click=escolher(1), icone=ft.Icons.FOLDER_OPEN),
                estilo.botao("Restaurar exemplos", on_click=restaurar, icone=ft.Icons.REFRESH),
                seletor_registro(0, app.estado.a),
                seletor_registro(1, app.estado.b),
            ),
            estilo.corpo(estilo.titulo("Genes em análise"), caixa),
        ],
        spacing=0,
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )


# ------------------------------------------------------------ banco (nuvem)
class _TelaBanco(ft.Column):
    def __init__(self, app):
        self.app = app
        self.lista = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=8)
        self.status = ft.Text(color=ft.Colors.BLACK)
        self.carregando = ft.ProgressRing(width=22, height=22, visible=False)
        super().__init__(
            [
                estilo.cabecalho(
                    "Banco de Dados",
                    estilo.botao("Enviar arquivo", on_click=self.enviar, icone=ft.Icons.CLOUD_UPLOAD),
                    estilo.botao("Atualizar lista", on_click=self.carregar, icone=ft.Icons.REFRESH),
                    self.carregando,
                ),
                estilo.corpo(
                    estilo.titulo("Envios para o banco de dados:"),
                    self.status,
                    ft.Container(
                        content=self.lista,
                        expand=True,
                        bgcolor=estilo.VERDE_CAIXA,
                        border=ft.Border.all(1, ft.Colors.BLACK),
                        border_radius=10,
                        padding=15,
                    ),
                ),
            ],
            spacing=0,
            expand=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    @property
    def user_id(self):
        return self.app.estado.usuario["_id"]

    def did_mount(self):
        self.page.run_task(self.carregar)

    def _ocupado(self, sim: bool):
        self.carregando.visible = sim
        self.update()

    async def carregar(self, _=None):
        self._ocupado(True)
        try:
            arquivos = await asyncio.to_thread(database.listar_arquivos, self.user_id)
        except database.ErroBanco as erro:
            self.status.value = str(erro)
            self._ocupado(False)
            return
        self.lista.controls = [self._item(a) for a in arquivos]
        self.status.value = f"{len(arquivos)} arquivo(s) enviado(s)." if arquivos else "Nenhum arquivo enviado ainda."
        self._ocupado(False)

    def _item(self, arquivo: database.ArquivoSalvo) -> ft.Control:
        detalhes = []
        if arquivo.tamanho is not None:
            detalhes.append(f"{arquivo.tamanho / 1024:.1f} KB")
        if arquivo.enviado_em:
            detalhes.append(arquivo.enviado_em.strftime("%d/%m/%Y %H:%M"))
        return ft.Container(
            bgcolor=ft.Colors.WHITE,
            border=ft.Border.all(1, ft.Colors.BLACK),
            border_radius=8,
            content=ft.ListTile(
                leading=ft.Icon(ft.Icons.DESCRIPTION, color=ft.Colors.BLACK),
                title=ft.Text(arquivo.nome, color=ft.Colors.BLACK, weight=ft.FontWeight.BOLD),
                subtitle=ft.Text(" · ".join(detalhes), color=ft.Colors.BLACK_54) if detalhes else None,
                trailing=ft.Row(
                    [
                        ft.IconButton(ft.Icons.DOWNLOAD, tooltip="Baixar", on_click=self._baixar(arquivo)),
                        ft.IconButton(ft.Icons.LOOKS_ONE, tooltip="Usar como gene A", on_click=self._usar(arquivo, 0)),
                        ft.IconButton(ft.Icons.LOOKS_TWO, tooltip="Usar como gene B", on_click=self._usar(arquivo, 1)),
                        ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip="Excluir", on_click=self._excluir(arquivo)),
                    ],
                    tight=True,
                    spacing=0,
                ),
            ),
        )

    async def _obter(self, arquivo):
        try:
            return await asyncio.to_thread(database.baixar_arquivo, self.user_id, arquivo.id)
        except database.ErroBanco as erro:
            self.app.avisar(str(erro), erro=True)
            return None

    def _baixar(self, arquivo):
        async def acao(_):
            obtido = await self._obter(arquivo)
            if obtido:
                await self.app.salvar_arquivo(*obtido)
        return acao

    def _usar(self, arquivo, posicao: int):
        async def acao(_):
            obtido = await self._obter(arquivo)
            if not obtido:
                return
            nome, dados = obtido
            try:
                gene = Gene.de_texto(nome, dados.decode("utf-8", errors="replace"))
            except ValueError as erro:
                self.app.avisar(f"{nome}: {erro}", erro=True)
                return
            self.app.estado.genes[posicao] = gene
            self.app.invalidar_telas(manter_atual=True)
            self.app.avisar(f"Gene {'AB'[posicao]} agora é {nome}")
        return acao

    def _excluir(self, arquivo):
        async def confirmar(_):
            self.app.page.pop_dialog()
            try:
                await asyncio.to_thread(database.excluir_arquivo, self.user_id, arquivo.id)
            except database.ErroBanco as erro:
                self.app.avisar(str(erro), erro=True)
                return
            self.app.avisar(f"{arquivo.nome} excluído.")
            await self.carregar()

        def acao(_):
            self.app.page.show_dialog(
                ft.AlertDialog(
                    title=ft.Text("Excluir arquivo?"),
                    content=ft.Text(f"{arquivo.nome} será removido do banco de dados."),
                    actions=[
                        ft.TextButton("Cancelar", on_click=lambda _: self.app.page.pop_dialog()),
                        ft.TextButton("Excluir", on_click=confirmar),
                    ],
                )
            )
        return acao

    async def enviar(self, _):
        escolhido = await self.app.escolher_arquivo()
        if not escolhido:
            return
        nome, dados = escolhido
        self._ocupado(True)
        try:
            await asyncio.to_thread(database.salvar_arquivo, self.user_id, nome, dados)
        except database.ErroBanco as erro:
            self.app.avisar(str(erro), erro=True)
            self._ocupado(False)
            return
        self.app.avisar(f"{nome} enviado com sucesso!")
        await self.carregar()


def tela_banco(app) -> ft.Control:
    if not app.estado.logado:
        return ft.Column(
            [
                estilo.cabecalho("Banco de Dados"),
                estilo.corpo(
                    ft.Text(
                        "Você está usando o app sem conta. Entre com sua conta para enviar e baixar "
                        "arquivos do banco de dados.",
                        color=ft.Colors.BLACK,
                        size=16,
                    ),
                    estilo.botao_principal("Fazer login", on_click=lambda _: app.sair(), largura=200),
                ),
            ],
            spacing=0,
            expand=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
    return _TelaBanco(app)


# --------------------------------------------------------------- pesquisar
def tela_pesquisar(app) -> ft.Control:
    termo = ft.TextField(
        hint_text="Pesquise por gene, organismo, artigo…",
        color=ft.Colors.BLACK,
        bgcolor=ft.Colors.WHITE,
        width=300,
        dense=True,
    )
    banco = ft.Dropdown(
        value="Genoma (Nucleotide)",
        width=220,
        dense=True,
        options=[ft.DropdownOption(key=nome, text=nome) for nome in ncbi.BANCOS],
        bgcolor=ft.Colors.WHITE,
    )
    status = ft.Text(color=ft.Colors.BLACK)
    resultados = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=12)
    carregando = ft.ProgressRing(width=22, height=22, visible=False)

    def baixar(resultado: ncbi.Resultado):
        async def acao(_):
            try:
                texto = await asyncio.to_thread(ncbi.baixar_fasta, resultado)
            except ncbi.ErroNCBI as erro:
                app.avisar(str(erro), erro=True)
                return None
            return texto
        return acao

    def salvar(resultado):
        async def acao(e):
            texto = await baixar(resultado)(e)
            if texto:
                await app.salvar_arquivo(f"{resultado.uid}.fasta", texto.encode("utf-8"))
        return acao

    def usar(resultado, posicao: int):
        async def acao(e):
            texto = await baixar(resultado)(e)
            if not texto:
                return
            try:
                gene = Gene.de_texto(f"{resultado.uid}.fasta", texto)
            except ValueError as erro:
                app.avisar(str(erro), erro=True)
                return
            app.estado.genes[posicao] = gene
            app.invalidar_telas(manter_atual=True)  # mantém os resultados da pesquisa
            app.avisar(f"Gene {'AB'[posicao]} agora é {resultado.uid} ({gene.tamanho})")
        return acao

    def copiar_id(uid: str):
        async def acao(_):
            await app.copiar(uid, "ID")
        return acao

    def abrir(url: str):
        async def acao(_):
            await app.abrir_url(url)
        return acao

    def cartao(r: ncbi.Resultado) -> ft.Control:
        botoes = [
            ft.Button("Abrir no NCBI", icon=ft.Icons.OPEN_IN_NEW, on_click=abrir(r.url_pagina),
                      bgcolor=ft.Colors.ORANGE, color=ft.Colors.WHITE),
            ft.Button("Copiar ID", icon=ft.Icons.CONTENT_COPY, on_click=copiar_id(r.uid),
                      bgcolor=ft.Colors.BLUE, color=ft.Colors.WHITE),
        ]
        if r.tem_fasta:
            botoes += [
                ft.Button("Baixar FASTA", icon=ft.Icons.DOWNLOAD, on_click=salvar(r),
                          bgcolor=ft.Colors.GREEN, color=ft.Colors.WHITE),
                ft.Button("Usar como gene A", on_click=usar(r, 0)),
                ft.Button("Usar como gene B", on_click=usar(r, 1)),
            ]
        return ft.Container(
            content=ft.Column(
                [
                    ft.Text(r.titulo, color=ft.Colors.BLACK, size=14, weight=ft.FontWeight.BOLD, selectable=True),
                    ft.Text(f"ID: {r.uid}", color=ft.Colors.BLACK, size=12, selectable=True),
                    ft.Row(botoes, wrap=True, spacing=10, run_spacing=8),
                ],
                spacing=8,
            ),
            border=ft.Border.all(1, ft.Colors.BLACK),
            border_radius=5,
            padding=16,
            bgcolor=estilo.AZUL_CABECALHO,
        )

    async def buscar(_=None):
        carregando.visible = True
        botao_buscar.disabled = True
        status.value = "Buscando…"
        resultados.controls.clear()
        app.page.update()
        try:
            achados, total = await asyncio.to_thread(ncbi.buscar, termo.value, banco.value)
            resultados.controls = [cartao(r) for r in achados]
            if not achados:
                status.value = "Nenhum resultado encontrado."
            else:
                status.value = f"Mostrando {len(achados)} de {total} resultado(s)."
        except ncbi.ErroNCBI as erro:
            status.value = str(erro)
        finally:
            carregando.visible = False
            botao_buscar.disabled = False
        app.page.update()

    termo.on_submit = buscar
    botao_buscar = estilo.botao("Buscar no NCBI", on_click=buscar, icone=ft.Icons.SEARCH)

    return ft.Column(
        [
            estilo.cabecalho("Pesquisar no NCBI", termo, banco, botao_buscar, carregando),
            estilo.corpo(estilo.titulo("Resultados:"), status, resultados),
        ],
        spacing=0,
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
