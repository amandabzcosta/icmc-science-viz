import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from coordenacao import nova_selecao
from dados import MAPA, METRICAS
from estado import FILTROS_PADRAO, autores_de_obras, obras_filtradas, selecionadas
from views import mapa, matriz, ranking, rede, serie_tempo, treemap

def figuras(filtros, sel):
    vis = obras_filtradas(filtros)
    recorte_ranking = selecionadas(sel, vis, "ranking")
    return {
        "mapa": mapa.figura("tema", vis, selecionadas(sel, vis)),
        "rede": rede.figura("comunidade", None, vis, selecionadas(sel, vis)),
        "matriz": matriz.figura("n_obras", vis, selecionadas(sel, vis, "matriz"), sel.get("par") if sel else None),
        "ranking": ranking.figura("intermediacao", "metrica",
                                  autores_de_obras(vis if recorte_ranking is None else recorte_ranking)),
        "serie": serie_tempo.figura("campo", "obras", "propria", vis, selecionadas(sel, vis)),
        "treemap": treemap.figura(vis, selecionadas(sel, vis, "treemap")),
    }

def mudaram(antes, depois):
    return [v for v in antes if antes[v].to_json() != depois[v].to_json()]

def eventos():
    autor = METRICAS.nlargest(1, "intermediacao")["autor_id"].iat[0]
    ponto_autor = {"points": [{"customdata": [autor]}]}
    tema0 = MAPA[MAPA["tema"] == 3]["obra_id"]
    return {
        "rede-grafico.clickData": ponto_autor,
        "rede-grafico.selectedData": {"points": [{"customdata": [a]} for a in METRICAS["autor_id"].head(15)]},
        "ranking-grafico.clickData": ponto_autor,
        "serie-grafico.selectedData": {"range": {"x2": [2014.6, 2019.4]}},
        "treemap-grafico.clickData": {"points": [{"id": "ICMC/Physical Sciences/Mathematics"}]},
        "mapa-grafico.selectedData": {"points": [{"customdata": [o]} for o in tema0]},
        "matriz-grafico.clickData": {"points": [{"x": "C11", "y": "C6"}]},
    }

def main():
    base = figuras(FILTROS_PADRAO, None)
    falhas = 0
    print("Brushing + linking: cada fonte de seleção precisa mudar pelo menos 2 visões")
    for fonte, evento in eventos().items():
        inicio = time.perf_counter()
        sel = nova_selecao(fonte, evento, "campo", FILTROS_PADRAO, None)
        alteradas = mudaram(base, figuras(FILTROS_PADRAO, sel))
        ms = (time.perf_counter() - inicio) * 1000
        ok = sel is not None and len(alteradas) >= 2
        falhas += not ok
        n = len(sel["obras"]) if sel else 0
        print(f"  {'ok ' if ok else 'ERRO'} {fonte:28s} {n:5d} obras  {ms:5.0f} ms  muda: {', '.join(alteradas)}")

    print("\nDynamic query: cada filtro precisa mudar pelo menos 2 visões")
    filtros = {"anos": {"anos": [2016, 2020]}, "min_citacoes": {"min_citacoes": 10},
               "campos": {"campos": ["Mathematics"]}, "so_internacional": {"so_internacional": True}}
    for nome, mudanca in filtros.items():
        inicio = time.perf_counter()
        f = {**FILTROS_PADRAO, **mudanca}
        alteradas = mudaram(base, figuras(f, None))
        ms = (time.perf_counter() - inicio) * 1000
        ok = len(alteradas) >= 2
        falhas += not ok
        print(f"  {'ok ' if ok else 'ERRO'} {nome:28s} {len(obras_filtradas(f)):5d} obras  {ms:5.0f} ms  "
              f"muda: {', '.join(alteradas)}")
    print(f"\n{'Tudo certo.' if not falhas else f'{falhas} falha(s).'}")
    sys.exit(1 if falhas else 0)

if __name__ == "__main__":
    main()
