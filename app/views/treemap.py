import plotly.express as px
from dash import Input, Output, State, ctx, dcc, html, no_update
from componentes import cartao, colunas_e_linhas, dica, lista_obras, painel_tabela
from dados import OBRAS
from estado import obras_filtradas, selecionadas
from tema import SEQUENCIAL, aplicar_tema, figura_vazia

NIVEIS = ["dominio", "campo", "subcampo", "topico"]
RAIZ = "ICMC"
LIMITE_COR = 5
DICA = ("Clique em um retângulo para descer um nível, ver as obras mais citadas daquela área "
        "e destacá-las nas outras visões.")

def recorte(visiveis=None, selecionadas=None):
    dados = OBRAS if visiveis is None else OBRAS[OBRAS["obra_id"].isin(visiveis)]
    return dados if selecionadas is None else dados[dados["obra_id"].isin(selecionadas)]

def figura(visiveis=None, selecionadas=None):
    dados = recorte(visiveis, selecionadas).dropna(subset=NIVEIS).assign(n=1)
    if dados.empty:
        return figura_vazia("Nenhuma obra neste recorte.", altura=480)
    fig = px.treemap(
        dados, path=[px.Constant(RAIZ if selecionadas is None else "Seleção")] + NIVEIS, values="n",
        color="citacoes_por_ano", color_continuous_scale=SEQUENCIAL, range_color=[0, LIMITE_COR],
        maxdepth=3,
    )
    fig.update_traces(
        hovertemplate="<b>%{label}</b><br>%{value} obras<br>Citações por ano (média): %{color:.2f}<extra></extra>",
        texttemplate="%{label}<br>%{value}", marker=dict(line=dict(width=2, color="white")),
        pathbar=dict(visible=True, thickness=22), root=dict(color="#f0efec"),
    )
    fig.update_layout(coloraxis_colorbar=dict(title=dict(text="Citações por ano<br>(média)", side="right"),
                                              thickness=12, tickvals=[0, 1, 2, 3, 4, 5],
                                              ticktext=["0", "1", "2", "3", "4", "≥ 5"]))
    return aplicar_tema(fig, altura=480)

def obras_do_caminho(id_retangulo, dados=OBRAS):
    partes = id_retangulo.split("/", maxsplit=len(NIVEIS))[1:]
    filtro = dados
    for nivel, valor in zip(NIVEIS, partes):
        filtro = filtro[filtro[nivel] == valor]
    return partes, filtro

def base_da_selecao(selecao):
    if not selecao:
        return None
    base = selecao.get("base") if selecao["origem"] == "treemap" else selecao["obras"]
    return None if base is None else set(base)

def tabela_subcampos(dados=OBRAS):
    return (dados.groupby(["campo", "subcampo"])
            .agg(Obras=("obra_id", "size"), **{"Citações por ano (média)": ("citacoes_por_ano", "mean")})
            .reset_index().sort_values("Obras", ascending=False)
            .rename(columns={"campo": "Campo", "subcampo": "Subcampo"}))

def layout():
    nota = html.P("Com uma seleção feita em outra visão, o treemap mostra só as obras selecionadas.", className="meta")
    return cartao("Hierarquia de tópicos", "Q2: quais áreas concentram a produção e qual o impacto de cada uma?",
                  [], dcc.Graph(id="treemap-grafico", config={"displaylogo": False}),
                  html.Div([nota, html.Div(id="treemap-detalhes", children=dica(DICA)),
                            painel_tabela("treemap-tabela")]))

def registrar_callbacks(app):
    @app.callback(Output("treemap-grafico", "figure"), Output("treemap-tabela", "columns"),
                  Output("treemap-tabela", "data"), Input("filtros", "data"), Input("selecao", "data"))
    def atualizar(filtros, selecao):
        if ctx.triggered_id == "selecao" and selecao and selecao["origem"] == "treemap":
            return no_update, no_update, no_update
        visiveis = obras_filtradas(filtros)
        sel = selecionadas(selecao, visiveis, ignorar_origem="treemap")
        return figura(visiveis, sel), *colunas_e_linhas(tabela_subcampos(recorte(visiveis, sel)))

    @app.callback(Output("treemap-detalhes", "children"), Input("treemap-grafico", "clickData"),
                  State("filtros", "data"), State("selecao", "data"))
    def detalhes(clique, filtros, selecao):
        if not clique or not clique["points"][0].get("id"):
            return dica(DICA)
        visiveis = obras_filtradas(filtros)
        base = base_da_selecao(selecao)
        partes, obras = obras_do_caminho(clique["points"][0]["id"],
                                         recorte(visiveis, None if base is None else base & visiveis))
        if not partes:
            return dica(DICA)
        return html.Div(className="detalhes", children=[
            html.H3(" › ".join(partes)),
            html.P(f"{len(obras)} obras · citações por ano (média): "
                   f"{obras['citacoes_por_ano'].mean():.2f}", className="meta"),
            html.P("Obras mais citadas:", className="meta"),
            lista_obras(obras),
        ])
