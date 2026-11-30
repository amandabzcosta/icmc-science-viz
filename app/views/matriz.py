import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, dcc, html
from scipy.cluster.hierarchy import leaves_list, linkage
from scipy.spatial.distance import squareform
from componentes import cartao, colunas_e_linhas, painel_tabela
from dados import MATRIZ, nome_comunidade
from estado import COMUNIDADES_DA_OBRA, obras_filtradas, pares_de_comunidades, selecionadas
from tema import DIVERGENTE, SEQUENCIAL, TINTA, aplicar_tema

METRICAS = {
    "n_obras": "Coautoria (nº de obras em comum)",
    "coautoria_norm": "Coautoria normalizada pelo tamanho",
    "similaridade": "Proximidade temática (cosseno)",
    "potencial": "Potencial: temas próximos e pouca coautoria",
}
COMUNIDADES = sorted(MATRIZ["comunidade_a"].unique())
SIMILARIDADE = MATRIZ.pivot(index="comunidade_a", columns="comunidade_b", values="similaridade").loc[COMUNIDADES, COMUNIDADES]
ORDEM = [COMUNIDADES[i] for i in leaves_list(linkage(squareform(1 - SIMILARIDADE.to_numpy(), checks=False),
                                                     method="average"))]
ROTULOS = [f"C{c}" for c in ORDEM]
NOMES = np.array([[[nome_comunidade(a), nome_comunidade(b)] for b in ORDEM] for a in ORDEM])

def contagem_de_obras(obras):
    contagem = pares_de_comunidades(obras)
    z = pd.DataFrame(0.0, index=ORDEM, columns=ORDEM)
    for (a, b), n in contagem.items():
        z.loc[a, b] = z.loc[b, a] = n
    return z

def valores(metrica, obras):
    if metrica == "n_obras":
        z = contagem_de_obras(obras)
    else:
        z = MATRIZ.pivot(index="comunidade_a", columns="comunidade_b", values=metrica).loc[ORDEM, ORDEM]
    z = z.astype(float)
    np.fill_diagonal(z.values, np.nan)
    return z

def figura(metrica, visiveis=None, selecionadas=None, par=None):
    recorte = selecionadas if selecionadas is not None else (visiveis if visiveis is not None else COMUNIDADES_DA_OBRA)
    z = valores(metrica, recorte)
    formato = ".0f" if metrica == "n_obras" else ".2f"
    escala = dict(colorscale=DIVERGENTE, zmid=0) if metrica == "potencial" else dict(colorscale=SEQUENCIAL, zmin=0)
    fig = go.Figure(go.Heatmap(
        z=z.to_numpy(), x=ROTULOS, y=ROTULOS, customdata=NOMES, xgap=1, ygap=1, **escala,
        colorbar=dict(title=dict(text=METRICAS[metrica], side="right"), thickness=12),
        text=np.where(z.to_numpy() > 0, z.fillna(0).astype(int).astype(str).to_numpy(), "") if metrica == "n_obras" else None,
        texttemplate="%{text}" if metrica == "n_obras" else None, textfont=dict(size=10),
        hovertemplate=f"<b>%{{customdata[0]}}</b><br>× <b>%{{customdata[1]}}</b><br>"
                      f"{METRICAS[metrica]}: %{{z:{formato}}}<extra></extra>",
    ))
    if par:
        for a, b in {(par[0], par[1]), (par[1], par[0])}:
            i, j = ORDEM.index(a), ORDEM.index(b)
            fig.add_shape(type="rect", x0=j - 0.5, x1=j + 0.5, y0=i - 0.5, y1=i + 0.5,
                          line=dict(color=TINTA, width=3))
    fig.update_xaxes(side="top", tickfont=dict(size=11), showgrid=False)
    fig.update_yaxes(autorange="reversed", scaleanchor="x", tickfont=dict(size=11), showgrid=False)
    fig.update_layout(uirevision="matriz")
    return aplicar_tema(fig, altura=560)

def tabela(visiveis=None, selecionadas=None):
    recorte = selecionadas if selecionadas is not None else (visiveis if visiveis is not None else COMUNIDADES_DA_OBRA)
    obras = contagem_de_obras(recorte)
    pares = MATRIZ[MATRIZ["comunidade_a"] < MATRIZ["comunidade_b"]]
    return pd.DataFrame({
        "Comunidade A": pares["comunidade_a"].map(nome_comunidade),
        "Comunidade B": pares["comunidade_b"].map(nome_comunidade),
        "Obras em comum (recorte)": [int(obras.at[a, b]) for a, b in zip(pares["comunidade_a"], pares["comunidade_b"])],
        "Coautoria normalizada": pares["coautoria_norm"], "Proximidade temática": pares["similaridade"],
        "Potencial": pares["potencial"],
    }).sort_values("Potencial", ascending=False)

def layout():
    controles = [dcc.RadioItems(id="matriz-metrica", value="n_obras", inline=True,
                                options=[{"label": v.split(" (")[0].split(":")[0], "value": k}
                                         for k, v in METRICAS.items()])]
    nota = html.P("Comunidades em ordem de proximidade temática (as de temas parecidos ficam lado a lado). "
                  "Só a coautoria muda com filtros e seleção; a proximidade e o potencial são do conjunto completo. "
                  "Clique em uma célula para destacar as obras das duas comunidades nas outras visões.", className="meta")
    return cartao("Matriz entre comunidades",
                  "Q1: quem colabora com quem? · Q6: que grupos têm temas próximos, mas pouca coautoria?",
                  controles, dcc.Graph(id="matriz-grafico", config={"displaylogo": False}),
                  html.Div([nota, painel_tabela("matriz-tabela")]))

def registrar_callbacks(app):
    @app.callback(Output("matriz-grafico", "figure"), Output("matriz-tabela", "columns"),
                  Output("matriz-tabela", "data"),
                  Input("matriz-metrica", "value"), Input("filtros", "data"), Input("selecao", "data"))
    def atualizar(metrica, filtros, selecao):
        visiveis = obras_filtradas(filtros)
        sel = selecionadas(selecao, visiveis, ignorar_origem="matriz")
        par = selecao.get("par") if selecao else None
        return figura(metrica, visiveis, sel, par), *colunas_e_linhas(tabela(visiveis, sel))
