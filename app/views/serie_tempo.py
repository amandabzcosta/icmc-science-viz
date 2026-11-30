import textwrap
import numpy as np
import plotly.graph_objects as go
from dash import Input, Output, dcc, html
from plotly.subplots import make_subplots
from componentes import cartao, colunas_e_linhas, painel_tabela
from dados import CINZA_OUTROS, OBRAS, PALETA
from estado import obras_filtradas, selecionadas
from tema import TINTA_FRACA, aplicar_tema, figura_vazia

N_SERIES = 6
COLUNAS = 3
ANOS = (int(OBRAS["ano"].min()), int(OBRAS["ano"].max()))
METRICAS = {
    "obras": "Nº de obras",
    "percentual": "% das obras do ano",
    "citacoes": "Citações médias por obra",
}
ESCALAS = {"propria": "Escala própria de cada painel", "comum": "Escala comum"}

def grupos_fixos(nivel, dados=OBRAS):
    return dados[nivel].value_counts().head(N_SERIES).index.tolist()

def tabela_por_ano(nivel, dados=OBRAS, principais=None):
    principais = principais or grupos_fixos(nivel, dados)
    dados = dados.assign(grupo=dados[nivel].where(dados[nivel].isin(principais), "Outros"))
    tabela = dados.groupby(["ano", "grupo"]).agg(obras=("obra_id", "size"), citacoes=("citacoes", "mean"))
    return tabela.reset_index(), principais + ["Outros"]

def valores(tabela, metrica, total_do_ano=None):
    coluna = "citacoes" if metrica == "citacoes" else "obras"
    largura = tabela.pivot(index="ano", columns="grupo", values=coluna).fillna(0)
    if metrica == "percentual":
        total = largura.sum(axis=1) if total_do_ano is None else total_do_ano
        largura = largura.div(total.replace(0, np.nan), axis=0).fillna(0) * 100
    return largura

def series(nivel, metrica, visiveis=None, selecionadas=None):
    dados = OBRAS if visiveis is None else OBRAS[OBRAS["obra_id"].isin(visiveis)]
    tabela, ordem = tabela_por_ano(nivel, dados)
    base = valores(tabela, metrica).reindex(columns=ordem, fill_value=0)
    if selecionadas is None:
        return dados, ordem, base, None
    parte = dados[dados["obra_id"].isin(selecionadas)]
    tabela_sel, _ = tabela_por_ano(nivel, parte, ordem[:-1])
    total = tabela.groupby("ano")["obras"].sum()
    sel = valores(tabela_sel, metrica, total).reindex(index=base.index, columns=ordem, fill_value=0)
    return dados, ordem, base, sel

def titulo_painel(grupo, total):
    nome = "<br>".join(textwrap.wrap(grupo, 28))
    return f"{nome}<br>({total:,} obras)".replace(",", ".")

def figura(nivel, metrica, escala="propria", visiveis=None, selecionadas=None):
    dados, ordem, base, sel = series(nivel, metrica, visiveis, selecionadas)
    if dados.empty:
        return figura_vazia("Nenhuma obra no filtro.", altura=470)
    totais = dados[nivel].value_counts()
    principais = ordem[:-1]
    linhas = (len(principais) + COLUNAS - 1) // COLUNAS
    fig = make_subplots(rows=linhas, cols=COLUNAS, shared_xaxes=True, vertical_spacing=0.2, horizontal_spacing=0.06,
                        subplot_titles=[titulo_painel(g, totais[g]) for g in principais])
    sufixo = "%" if metrica == "percentual" else ""
    formato = "%{y:.1f}" if metrica != "obras" else "%{y:.0f}"
    for i, grupo in enumerate(principais):
        linha, coluna = i // COLUNAS + 1, i % COLUNAS + 1
        cor, preenchimento = (PALETA[0], "rgba(42,120,214,0.12)") if sel is None else (CINZA_OUTROS, "rgba(168,166,159,0.15)")
        fig.add_trace(go.Scatter(
            x=base.index, y=base[grupo], name=grupo, mode="lines", showlegend=False,
            line=dict(color=cor, width=2 if sel is None else 1.5), fill="tozeroy", fillcolor=preenchimento,
            hovertemplate=f"<b>{grupo}</b>{'' if sel is None else ' · todas'}<br>%{{x}}: {formato}{sufixo}<extra></extra>",
        ), row=linha, col=coluna)
        if sel is not None:
            fig.add_trace(go.Scatter(
                x=sel.index, y=sel[grupo], name=grupo, mode="lines", showlegend=False,
                line=dict(color=PALETA[0], width=2.5), fill="tozeroy", fillcolor="rgba(42,120,214,0.18)",
                hovertemplate=f"<b>{grupo}</b> · seleção<br>%{{x}}: {formato}{sufixo}<extra></extra>",
            ), row=linha, col=coluna)
        fig.add_vrect(x0=2025.5, x1=2026.5, fillcolor="#f0efec", opacity=0.7, line_width=0, layer="below",
                      row=linha, col=coluna)
    fig.update_annotations(font_size=13)
    legenda = "faixa cinza = 2026 parcial" if sel is None else "azul = seleção · cinza = todas as obras do filtro · faixa = 2026 parcial"
    fig.add_annotation(text=legenda, xref="paper", yref="paper", x=1, y=-0.07,
                       showarrow=False, xanchor="right", yanchor="top", font=dict(size=11, color=TINTA_FRACA))
    if escala == "comum":
        fig.update_yaxes(matches="y")
    fig.update_yaxes(rangemode="tozero")
    fig.update_xaxes(dtick=4, showticklabels=True, range=[ANOS[0] - 0.5, ANOS[1] + 0.5])
    fig.update_layout(hovermode="x", dragmode="select", selectdirection="h", uirevision=f"serie-{nivel}")
    aplicar_tema(fig, altura=470)
    fig.update_layout(margin=dict(l=10, r=10, t=60, b=60))
    return fig

def tabela(nivel, metrica, visiveis=None, selecionadas=None):
    _, ordem, base, sel = series(nivel, metrica, visiveis, selecionadas)
    return (base if sel is None else sel)[ordem].reset_index().rename(columns={"ano": "Ano"})

def layout():
    controles = [
        dcc.RadioItems(id="serie-metrica", value="obras", inline=True,
                       options=[{"label": v, "value": k} for k, v in METRICAS.items()]),
        dcc.RadioItems(id="serie-nivel", value="campo", inline=True,
                       options=[{"label": "Campo", "value": "campo"}, {"label": "Subcampo", "value": "subcampo"}]),
        dcc.RadioItems(id="serie-escala", value="propria", inline=True,
                       options=[{"label": v, "value": k} for k, v in ESCALAS.items()]),
    ]
    nota = html.P("Um painel por área (as 6 maiores do filtro). Arraste na horizontal sobre um painel para "
                  "selecionar as obras daquela área naqueles anos. Citações de obras recentes ainda estão crescendo.",
                  className="meta")
    return cartao("Evolução das áreas", "Q2: como as áreas e subáreas evoluíram em volume e impacto?",
                  controles, dcc.Graph(id="serie-grafico", config={"displaylogo": False}),
                  html.Div([nota, painel_tabela("serie-tabela")]))

def registrar_callbacks(app):
    @app.callback(Output("serie-grafico", "figure"), Output("serie-tabela", "columns"), Output("serie-tabela", "data"),
                  Input("serie-nivel", "value"), Input("serie-metrica", "value"), Input("serie-escala", "value"),
                  Input("filtros", "data"), Input("selecao", "data"))
    def atualizar(nivel, metrica, escala, filtros, selecao):
        visiveis = obras_filtradas(filtros)
        sel = selecionadas(selecao, visiveis)
        return (figura(nivel, metrica, escala, visiveis, sel),
                *colunas_e_linhas(tabela(nivel, metrica, visiveis, sel), casas=1))
