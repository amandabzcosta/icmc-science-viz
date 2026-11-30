from pathlib import Path
import pandas as pd
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

PASTA = Path("data/processed")
PERIODOS = {"2010–2015": (2010, 2015), "2016–2020": (2016, 2020), "2021–2025": (2021, 2025)}
FAIXAS_EQUIPE = [(1, 1, "1"), (2, 3, "2–3"), (4, 6, "4–6"), (7, 10_000, "7+")]

def faixa_equipe(n):
    return next(rotulo for minimo, maximo, rotulo in FAIXAS_EQUIPE if minimo <= n <= maximo)

def q4(mapa):
    print("=" * 70, "\nQ4 — Os temas dos textos coincidem com as comunidades de coautoria?\n")
    com = mapa.dropna(subset=["comunidade"])
    print(f"Obras com comunidade (ao menos um autor na rede): {len(com)} de {len(mapa)}")
    com = com[com["tema"] >= 0]
    print(f"... e com tema (texto em inglês): {len(com)}")
    print(f"NMI temas × comunidades: {normalized_mutual_info_score(com['comunidade'], com['tema']):.2f}")
    print(f"ARI temas × comunidades: {adjusted_rand_score(com['comunidade'], com['tema']):.2f}")

    contagem = pd.crosstab(com["tema"], com["comunidade"])
    fracao = contagem.div(contagem.sum(axis=1), axis=0)
    resumo = pd.DataFrame({
        "obras": contagem.sum(axis=1),
        "comunidade principal": contagem.idxmax(axis=1),
        "% na principal": (fracao.max(axis=1) * 100).round(0),
        "comunidades com >= 10%": (fracao >= 0.10).sum(axis=1),
    }).join(mapa[mapa["tema"] >= 0].groupby("tema")["rotulo_tema"].first().str.split(" · ").str[0])
    print("\nCada tema e a comunidade em que mais aparece (temas espalhados = >= 3 comunidades com >= 10%):")
    print(resumo.sort_values("% na principal").to_string())
    espalhados = resumo[resumo["comunidades com >= 10%"] >= 3]
    print(f"\nTemas espalhados por >= 3 comunidades: {len(espalhados)} de {len(resumo)}")
    print(f"Mediana da % na comunidade principal: {resumo['% na principal'].median():.0f}%")

def q5(obras):
    print("=" * 70, "\nQ5 — Colaboração internacional e equipes maiores têm mais citações?\n")
    o = obras[obras["ano"] <= 2025].dropna(subset=["citacoes_normalizadas"]).assign(
        equipe=lambda d: d["n_autores"].map(faixa_equipe),
        periodo=lambda d: pd.cut(d["ano"], [2009, 2015, 2020, 2025], labels=list(PERIODOS)))
    print(f"Obras de 2010 a 2025 com citação normalizada: {len(o)} (2026 fica de fora por estar incompleto)")
    print("Mediana das citações normalizadas (1,0 = média do mesmo ano e campo):\n")
    print("Internacional:", o.groupby("internacional")["citacoes_normalizadas"].agg(["median", "size"])
          .round(2).to_dict("index"))
    print("Tamanho da equipe:", o.groupby("equipe")["citacoes_normalizadas"].agg(["median", "size"])
          .reindex([f[2] for f in FAIXAS_EQUIPE]).round(2).to_dict("index"))
    corr = o[["n_autores", "n_paises", "citacoes_normalizadas"]].corr(method="spearman")["citacoes_normalizadas"]
    print(f"Spearman com citações normalizadas: nº de autores {corr['n_autores']:.2f}, "
          f"nº de países {corr['n_paises']:.2f}")

    print("\nMediana por período (internacional × nacional):")
    print(o.pivot_table(index="periodo", columns="internacional", values="citacoes_normalizadas",
                        aggfunc="median", observed=True).round(2).to_string())
    principais = o["campo"].value_counts().head(6).index
    print("\nMediana por campo (6 maiores; internacional × nacional):")
    tabela = o[o["campo"].isin(principais)].pivot_table(index="campo", columns="internacional",
                                                       values="citacoes_normalizadas", aggfunc="median")
    tabela["razão"] = tabela[True] / tabela[False]
    print(tabela.round(2).to_string())

def intermediarios(a, b, metricas, arestas, n=3):
    comunidade = metricas.set_index("autor_id")["comunidade"]
    ligacoes = pd.concat([arestas[["autor_a", "autor_b"]],
                          arestas[["autor_b", "autor_a"]].set_axis(["autor_a", "autor_b"], axis=1)])
    ligacoes["com_vizinho"] = ligacoes["autor_b"].map(comunidade)
    vizinhas = ligacoes.groupby("autor_a")["com_vizinho"].apply(set)
    liga = [autor for autor, coms in vizinhas.items() if {a, b} <= coms | {comunidade[autor]}]
    return metricas[metricas["autor_id"].isin(liga)].nlargest(n, "intermediacao")

def q6(matriz, comunidades, metricas, arestas):
    print("=" * 70, "\nQ6 — Que pares de comunidades têm temas próximos, mas pouca coautoria?\n")
    rotulo = comunidades.set_index("comunidade")["rotulo"].str.split(" · ").str[0]
    pares = matriz[matriz["comunidade_a"] < matriz["comunidade_b"]]
    print(f"Spearman similaridade temática × coautoria normalizada (pares diferentes): "
          f"{pares['similaridade'].corr(pares['coautoria_norm'], method='spearman'):.2f}")
    print("\nPares de maior potencial (similaridade alta, coautoria baixa) e quem poderia intermediá-los:")
    for p in pares.nlargest(5, "potencial").itertuples():
        print(f"\n  C{p.comunidade_a} ({rotulo[p.comunidade_a]}) × C{p.comunidade_b} ({rotulo[p.comunidade_b]}): "
              f"similaridade {p.similaridade:.2f}, {p.n_obras} obras em comum, potencial {p.potencial:.2f}")
        meio = intermediarios(p.comunidade_a, p.comunidade_b, metricas, arestas)
        for m in meio.itertuples():
            print(f"      {m.nome} (C{m.comunidade}) · intermediação {m.intermediacao:.3f}")
        if meio.empty:
            print("      nenhum autor tem coautores nas duas comunidades")

def main():
    obras = pd.read_parquet(PASTA / "obras.parquet")
    mapa = pd.read_parquet(PASTA / "mapa_semantico.parquet")
    matriz = pd.read_parquet(PASTA / "matriz_comunidades.parquet")
    comunidades = pd.read_parquet(PASTA / "comunidades.parquet")
    metricas = pd.read_parquet(PASTA / "metricas_autores.parquet")
    arestas = pd.read_parquet(PASTA / "arestas_coautoria.parquet")
    arestas = arestas[arestas["no_componente_gigante"]]
    pd.set_option("display.width", 160)
    q4(mapa)
    q5(obras)
    q6(matriz, comunidades, metricas, arestas)

if __name__ == "__main__":
    main()
