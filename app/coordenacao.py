import math
from dash import Input, Output, State, ctx, dcc, html, no_update
from dados import METRICAS, OBRAS
from estado import FILTROS_PADRAO, OBRAS_DO_AUTOR, obras_das_comunidades, obras_de_autores, obras_filtradas
from views import serie_tempo, treemap

CITACOES_MINIMAS = [0, 1, 5, 10, 25, 50, 100]
NOME_AUTOR = METRICAS.set_index("autor_id")["nome"].to_dict()
ORIGENS = {"rede": "na rede", "ranking": "nos autores-ponte", "serie": "na evolução das áreas",
           "treemap": "no treemap", "mapa": "no mapa semântico", "matriz": "na matriz"}

def barra():
    anos = FILTROS_PADRAO["anos"]
    return html.Section(className="barra-filtros", children=[
        dcc.Store(id="filtros", data=FILTROS_PADRAO),
        dcc.Store(id="selecao", data=None),
        html.Div(className="filtro filtro-anos", children=[
            html.Label("Anos", htmlFor="filtro-anos"),
            dcc.RangeSlider(id="filtro-anos", min=anos[0], max=anos[1], step=1, value=anos,
                            marks={a: str(a) for a in [*range(anos[0], anos[1], 4), anos[1]]},
                            tooltip={"placement": "bottom"}),
        ]),
        html.Div(className="filtro", children=[
            html.Label("Citações (mínimo)", htmlFor="filtro-citacoes"),
            dcc.Slider(id="filtro-citacoes", min=0, max=len(CITACOES_MINIMAS) - 1, step=1, value=0,
                       marks={i: str(v) for i, v in enumerate(CITACOES_MINIMAS)}),
        ]),
        html.Div(className="filtro filtro-campos", children=[
            html.Label("Campos", htmlFor="filtro-campos"),
            dcc.Dropdown(id="filtro-campos", options=OBRAS["campo"].value_counts().index.tolist(), multi=True,
                         placeholder="Todos os campos"),
        ]),
        html.Div(className="filtro", children=[
            dcc.Checklist(id="filtro-internacional", value=[],
                          options=[{"label": "Só obras internacionais", "value": "sim"}]),
            html.Button("Limpar filtros", id="limpar-filtros", className="botao"),
        ]),
        html.Div(className="resumo-recorte", children=[
            html.Span(id="resumo-recorte"),
            html.Button("Limpar seleção", id="limpar-selecao", className="botao"),
        ]),
    ])

def selecao(origem, obras, descricao, **extra):
    if not obras:
        return None
    return {"origem": origem, "obras": sorted(obras), "descricao": descricao, **extra}

def da_serie(selecionado, nivel, filtros):
    if not selecionado or not selecionado.get("range"):
        return None
    eixo, (inicio, fim) = next(iter(selecionado["range"].items()))
    anos = (math.ceil(inicio), math.floor(fim))
    visiveis = obras_filtradas(filtros)
    paineis = serie_tempo.grupos_fixos(nivel, OBRAS[OBRAS["obra_id"].isin(visiveis)])
    painel = int(eixo[1:] or 1) - 1
    if anos[0] > anos[1] or painel >= len(paineis):
        return None
    grupo = paineis[painel]
    obras = OBRAS[OBRAS["ano"].between(*anos) & (OBRAS[nivel] == grupo)]["obra_id"]
    return selecao("serie", set(obras) & visiveis, f"{grupo}, {anos[0]}–{anos[1]}")

FONTES = ["rede-grafico.clickData", "rede-grafico.selectedData", "ranking-grafico.clickData",
          "serie-grafico.selectedData", "treemap-grafico.clickData", "mapa-grafico.selectedData",
          "matriz-grafico.clickData"]

def nova_selecao(fonte, evento, nivel, filtros, anterior):
    if fonte not in FONTES or not evento:
        return None
    if fonte in ("rede-grafico.clickData", "ranking-grafico.clickData"):
        ponto = evento["points"][0]
        if "customdata" not in ponto:
            return None
        autor = ponto["customdata"][0]
        return selecao(fonte.split("-")[0], OBRAS_DO_AUTOR.get(autor, set()), f"obras de {NOME_AUTOR[autor]}")
    if fonte == "rede-grafico.selectedData":
        autores = {p["customdata"][0] for p in evento.get("points", []) if "customdata" in p}
        return selecao("rede", obras_de_autores(autores), f"obras de {len(autores)} autores da rede")
    if fonte == "serie-grafico.selectedData":
        return da_serie(evento, nivel, filtros)
    if fonte == "treemap-grafico.clickData":
        partes, obras = treemap.obras_do_caminho(evento["points"][0].get("id") or "")
        base = treemap.base_da_selecao(anterior)
        obras = set(obras["obra_id"]) if base is None else set(obras["obra_id"]) & base
        extra = {} if base is None else {"base": sorted(base)}
        return selecao("treemap", obras, " › ".join(partes[-2:]), **extra) if partes else None
    if fonte == "mapa-grafico.selectedData":
        obras = {p["customdata"][0] for p in evento.get("points", [])}
        return selecao("mapa", obras, f"{len(obras)} obras marcadas no mapa")
    ponto = evento["points"][0]
    a, b = int(ponto["y"][1:]), int(ponto["x"][1:])
    nome = f"C{a}" if a == b else f"C{a} e C{b}"
    return selecao("matriz", obras_das_comunidades(a, b), f"obras das comunidades {nome}", par=[a, b])

def registrar_callbacks(app):
    @app.callback(Output("filtros", "data"), Input("filtro-anos", "value"), Input("filtro-citacoes", "value"),
                  Input("filtro-campos", "value"), Input("filtro-internacional", "value"))
    def atualizar_filtros(anos, citacoes, campos, internacional):
        return {"anos": anos, "min_citacoes": CITACOES_MINIMAS[citacoes], "campos": campos or [],
                "so_internacional": bool(internacional)}

    @app.callback(Output("filtro-anos", "value"), Output("filtro-citacoes", "value"),
                  Output("filtro-campos", "value"), Output("filtro-internacional", "value"),
                  Input("limpar-filtros", "n_clicks"), prevent_initial_call=True)
    def limpar_filtros(_):
        return FILTROS_PADRAO["anos"], 0, [], []

    @app.callback(Output("selecao", "data"),
                  *[Input(*fonte.split(".")) for fonte in FONTES], Input("limpar-selecao", "n_clicks"),
                  State("serie-nivel", "value"), State("filtros", "data"), State("selecao", "data"),
                  prevent_initial_call=True)
    def atualizar_selecao(*args):
        nivel, filtros, anterior = args[-3:]
        fonte, evento = ctx.triggered[0]["prop_id"], ctx.triggered[0]["value"]
        if fonte.endswith(".selectedData") and not (evento or {}).get("points") and not (evento or {}).get("range"):
            return no_update
        return nova_selecao(fonte, evento, nivel, filtros, anterior)

    @app.callback(Output("resumo-recorte", "children"), Input("filtros", "data"), Input("selecao", "data"))
    def resumir(filtros, sel):
        visiveis = obras_filtradas(filtros)
        texto = f"{len(visiveis):,} de {len(OBRAS):,} obras no filtro".replace(",", ".")
        if not sel:
            return [html.Strong(texto), " · nenhuma seleção (clique ou use o laço em qualquer visão)"]
        n = len(set(sel["obras"]) & visiveis)
        return [html.Strong(texto), f" · seleção {ORIGENS[sel['origem']]}: {sel['descricao']} ",
                html.Strong(f"({n:,} obras)".replace(",", "."))]
