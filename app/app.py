from dash import Dash, html
from dados import AUTORIAS, METRICAS, OBRAS
import coordenacao
from views import mapa, matriz, rede, ranking, serie_tempo, treemap

app = Dash(__name__, title="ICMC Science Viz")

anos = f"{OBRAS['ano'].min()}–{OBRAS['ano'].max()}"
n_autores = AUTORIAS["autor_id"].nunique()
cabecalho = html.Header([
    html.H1("Produção científica do ICMC-USP"),
    html.P(f"{len(OBRAS):,} obras ({anos}) · {n_autores:,} autores · {len(METRICAS):,} autores ICMC na rede "
           "· fonte: OpenAlex".replace(",", ".")),
])

VISOES = (mapa, rede, matriz, ranking, serie_tempo, treemap)

app.layout = html.Main([
    cabecalho,
    coordenacao.barra(),
    html.Div(className="grade", children=[visao.layout() for visao in VISOES]),
])

for visao in VISOES:
    visao.registrar_callbacks(app)
coordenacao.registrar_callbacks(app)

if __name__ == "__main__":
    app.run(debug=False)
