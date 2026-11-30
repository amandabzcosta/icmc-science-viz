import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, dcc, html
from componentes import cartao, colunas_e_linhas, painel_tabela
from dados import CINZA_OUTROS, MAPA, N_DESTAQUE, NOMES_TEMAS, PALETA, SIMBOLOS, grupo_comunidade, nome_comunidade
from estado import obras_filtradas, selecionadas
from tema import aplicar_tema, figura_vazia

CORES = {"tema": "Tema do texto", "comunidade": "Comunidade de coautoria", "campo": "Campo (OpenAlex)"}
OUTROS = {"tema": "Outros temas ou outro idioma", "comunidade": "Outras comunidades ou sem autor na rede", "campo": "Outros campos"}
TEXTO_HOVER = ("<b>%{customdata[1]}</b><br>%{customdata[2]} · %{customdata[5]}<br>"
               "Tema: %{customdata[3]}<br>Comunidade: %{customdata[4]}<extra></extra>")

def nome_da_comunidade(c):
    return nome_comunidade(int(c)) if pd.notna(c) else "sem autor na rede"

def grupos(cor_por):
    if cor_por == "tema":
        return MAPA["tema"].where(MAPA["tema"].between(0, N_DESTAQUE - 1)), NOMES_TEMAS
    if cor_por == "comunidade":
        grupo = MAPA["comunidade"].map(lambda c: grupo_comunidade(int(c)) if pd.notna(c) else None)
        return grupo, {g: nome_comunidade(g) for g in range(N_DESTAQUE)}
    principais = MAPA["campo"].value_counts().head(N_DESTAQUE).index.tolist()
    return MAPA["campo"].map({c: i for i, c in enumerate(principais)}), dict(enumerate(principais))

GRUPOS = {cor_por: grupos(cor_por) for cor_por in CORES}
HOVER = np.stack([MAPA["obra_id"], MAPA["titulo"].fillna("(sem título)").str.slice(0, 90), MAPA["ano"],
                  MAPA["tema"].map(NOMES_TEMAS), MAPA["comunidade"].map(nome_da_comunidade), MAPA["campo"]], axis=-1)

def figura(cor_por, visiveis=None, selecionadas=None):
    base = MAPA if visiveis is None else MAPA[MAPA["obra_id"].isin(visiveis)]
    if base.empty:
        return figura_vazia("Nenhuma obra no filtro.", altura=560)
    grupo, nomes = GRUPOS[cor_por]
    grupo = grupo.loc[base.index]
    tracos = []
    for g in [None] + list(range(N_DESTAQUE)):
        parte = base[grupo.isna()] if g is None else base[grupo == g]
        if parte.empty:
            continue
        if selecionadas is None:
            opacidade, tamanho = 0.7, 5
        else:
            dentro = parte["obra_id"].isin(selecionadas).to_numpy()
            opacidade, tamanho = np.where(dentro, 0.95, 0.06), np.where(dentro, 7, 4)
        tracos.append(go.Scattergl(
            x=parte["x"], y=parte["y"], mode="markers", name=OUTROS[cor_por] if g is None else nomes[g],
            marker=dict(size=tamanho, opacity=opacidade, color=CINZA_OUTROS if g is None else PALETA[g],
                        symbol="circle" if g is None else SIMBOLOS[g]),
            customdata=HOVER[parte.index], hovertemplate=TEXTO_HOVER,
        ))
    fig = go.Figure(tracos)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False, scaleanchor="x")
    fig.update_layout(dragmode="lasso", uirevision="mapa", hovermode="closest",
                      legend=dict(orientation="h", y=-0.02, yanchor="top", itemsizing="constant",
                                  itemclick="toggleothers", itemdoubleclick="toggle"))
    return aplicar_tema(fig, altura=560)

def tabela_temas(visiveis=None, selecionadas=None):
    dados = MAPA if visiveis is None else MAPA[MAPA["obra_id"].isin(visiveis)]
    if selecionadas is not None:
        dados = dados[dados["obra_id"].isin(selecionadas)]
    resumo = dados.groupby("tema").agg(Obras=("obra_id", "size"), resumo=("usou_resumo", "mean"),
                                       comunidade=("comunidade", lambda c: c.mode().iat[0] if c.notna().any() else None))
    return pd.DataFrame({
        "Tema": resumo.index.map(NOMES_TEMAS), "Obras": resumo["Obras"],
        "% com resumo": (resumo["resumo"] * 100).round(0),
        "Comunidade mais frequente": resumo["comunidade"].map(nome_da_comunidade),
        "Tópicos característicos": resumo.index.map(MAPA.groupby("tema")["rotulo_tema"].first()),
    }).sort_values("Obras", ascending=False)

def layout():
    controles = [dcc.RadioItems(id="mapa-cor", value="tema", inline=True,
                                options=[{"label": v, "value": k} for k, v in CORES.items()])]
    nota = html.P("Cada ponto é uma obra; textos parecidos (título + resumo) ficam próximos. Use o laço para "
                  "selecionar obras e vê-las nas outras visões. 32% das obras não têm resumo: a posição delas "
                  "vem só do título.", className="meta")
    return cartao("Mapa semântico das obras",
                  "Q4: os temas dos textos coincidem com as comunidades de coautoria? · Q6: quem tem temas próximos?",
                  controles, dcc.Graph(id="mapa-grafico", config={"scrollZoom": True, "displaylogo": False}),
                  html.Div([nota, painel_tabela("mapa-tabela")]))

def registrar_callbacks(app):
    @app.callback(Output("mapa-grafico", "figure"), Output("mapa-tabela", "columns"), Output("mapa-tabela", "data"),
                  Input("mapa-cor", "value"), Input("filtros", "data"), Input("selecao", "data"))
    def atualizar(cor_por, filtros, selecao):
        visiveis = obras_filtradas(filtros)
        sel = selecionadas(selecao, visiveis)
        return figura(cor_por, visiveis, sel), *colunas_e_linhas(tabela_temas(visiveis, sel), casas=0)
