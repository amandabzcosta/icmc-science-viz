import argparse
import json
import re
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import umap
from sklearn.cluster import KMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import normalize
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "collect"))
from openalex_api import carregar_config

PASTA = Path("data/processed")
PALAVRAS_PT = {"de", "da", "do", "das", "dos", "para", "com", "uma", "um", "em", "no", "na", "nos", "nas", "os", "as",
               "que", "por", "se", "ao", "aos", "sobre", "entre", "como", "mais", "este", "esta", "estes", "estas",
               "são", "pelo", "pela", "pelos", "pelas", "foi", "ser", "sua", "seu", "suas", "seus", "ou", "não",
               "também", "partir", "através", "trabalho", "artigo", "resultados", "uso"}
FUNCIONAIS_EN = {"the", "of", "and", "to", "in", "is", "for", "with", "that", "this", "are", "on", "we", "from", "by",
                 "an", "be", "which", "these", "our", "it", "was", "were", "using"}
FUNCIONAIS_PT = {"de", "da", "das", "dos", "para", "com", "uma", "em", "os", "ao", "aos", "que", "não", "são", "pelo",
                 "pela", "pelos", "pelas", "foi", "sua", "seu", "suas", "seus", "este", "esta", "como", "mais",
                 "também", "através"}
OUTRO_IDIOMA = -1

def textos(obras):
    return (obras["titulo"].fillna("") + ". " + obras["resumo"].fillna("")).str.strip()

def em_ingles(texto):
    palavras = re.findall(r"[^\W\d_]+", texto.lower())
    return sum(p in FUNCIONAIS_EN for p in palavras) >= sum(p in FUNCIONAIS_PT for p in palavras)

def vetores(textos_obras, n_componentes, semente):
    tfidf = TfidfVectorizer(stop_words=list(ENGLISH_STOP_WORDS | PALAVRAS_PT), min_df=3, max_df=0.5,
                            sublinear_tf=True, token_pattern=r"(?u)\b[^\W\d_]{3,}\b")
    matriz = tfidf.fit_transform(textos_obras)
    svd = TruncatedSVD(n_components=n_componentes, random_state=semente)
    reduzida = normalize(svd.fit_transform(matriz))
    return reduzida, len(tfidf.vocabulary_), float(svd.explained_variance_ratio_.sum())

def agrupar(vet, n_temas, faixa, semente):
    silhuetas = {}
    for k in range(faixa[0], faixa[1] + 1):
        rotulos = KMeans(n_clusters=k, n_init=10, random_state=semente).fit_predict(vet)
        silhuetas[k] = float(silhouette_score(vet, rotulos))
    rotulos = KMeans(n_clusters=n_temas, n_init=10, random_state=semente).fit_predict(vet)
    ordem = pd.Series(rotulos).value_counts().index
    return pd.Series(rotulos).map({antigo: novo for novo, antigo in enumerate(ordem)}).to_numpy(), silhuetas

def rotular_temas(tema, obras, n_termos=3):
    documentos = obras.assign(tema=tema).dropna(subset=["topico"]).groupby("tema")["topico"].apply(list)
    tfidf = TfidfVectorizer(analyzer=lambda lista: lista)
    matriz = tfidf.fit_transform(documentos)
    termos = tfidf.get_feature_names_out()
    rotulos = {}
    for linha, t in enumerate(documentos.index):
        pesos = matriz[linha].toarray().ravel()
        rotulos[t] = " · ".join(termos[i] for i in pesos.argsort()[::-1][:n_termos] if pesos[i] > 0)
    return rotulos

def comunidade_das_obras(autorias, metricas):
    com = autorias.merge(metricas[["autor_id", "comunidade"]], on="autor_id")
    contagem = com.groupby(["obra_id", "comunidade"]).size().reset_index(name="n")
    contagem = contagem.sort_values(["obra_id", "n", "comunidade"], ascending=[True, False, True])
    return contagem.drop_duplicates("obra_id").set_index("obra_id")["comunidade"]

def matriz_comunidades(vet, obras, autorias, metricas, comunidades, pares, ingles):
    posicao = pd.Series(range(len(obras)), index=obras["obra_id"])
    com = autorias.merge(metricas[["autor_id", "comunidade"]], on="autor_id")[["obra_id", "comunidade"]]
    com = com[com["obra_id"].isin(obras.loc[ingles, "obra_id"])].drop_duplicates()
    centroides = np.vstack([vet[posicao[com.loc[com["comunidade"] == c, "obra_id"]]].mean(axis=0)
                            for c in comunidades["comunidade"]])
    similaridade = normalize(centroides) @ normalize(centroides).T

    n_obras = comunidades.set_index("comunidade")["n_obras"]
    simetricos = pd.concat([pares, pares.rename(columns={"comunidade_a": "comunidade_b",
                                                          "comunidade_b": "comunidade_a"})])
    simetricos = simetricos.drop_duplicates(["comunidade_a", "comunidade_b"]).set_index(["comunidade_a", "comunidade_b"])
    linhas = []
    for i, a in enumerate(comunidades["comunidade"]):
        for j, b in enumerate(comunidades["comunidade"]):
            n = int(simetricos["n_obras"].get((a, b), 0))
            linhas.append({"comunidade_a": a, "comunidade_b": b, "n_obras": n,
                           "coautoria_norm": n / np.sqrt(n_obras[a] * n_obras[b]),
                           "similaridade": float(similaridade[i, j])})
    matriz = pd.DataFrame(linhas)
    fora = matriz["comunidade_a"] != matriz["comunidade_b"]
    matriz.loc[fora, "potencial"] = (matriz.loc[fora, "similaridade"].rank(pct=True)
                                     - matriz.loc[fora, "coautoria_norm"].rank(pct=True))
    return matriz

def main():
    parser = argparse.ArgumentParser(description="Mapa semântico das obras, temas e matriz entre comunidades")
    parser.add_argument("--config", default="config.yaml")
    args = parser.parse_args()
    cfg = carregar_config(args.config)["mapa_semantico"]
    semente = cfg["semente_aleatoria"]

    obras = pd.read_parquet(PASTA / "obras.parquet")
    autorias = pd.read_parquet(PASTA / "autorias.parquet")
    metricas = pd.read_parquet(PASTA / "metricas_autores.parquet")
    comunidades = pd.read_parquet(PASTA / "comunidades.parquet")
    pares = pd.read_parquet(PASTA / "pares_comunidades.parquet")

    texto = textos(obras)
    ingles = texto.map(em_ingles).to_numpy()
    vet, n_vocabulario, variancia = vetores(texto, cfg["svd_componentes"], semente)
    tema = np.full(len(obras), OUTRO_IDIOMA)
    tema[ingles], silhuetas = agrupar(vet[ingles], cfg["n_temas"], cfg["k_diagnostico"], semente)
    rotulos = rotular_temas(tema[ingles], obras[ingles]) | {OUTRO_IDIOMA: "Outro idioma (português, espanhol…)"}
    xy = umap.UMAP(n_neighbors=cfg["umap"]["n_neighbors"], min_dist=cfg["umap"]["min_dist"],
                   metric=cfg["umap"]["metric"], random_state=semente).fit_transform(vet)

    mapa = pd.DataFrame({"obra_id": obras["obra_id"], "x": xy[:, 0], "y": xy[:, 1], "tema": tema,
                         "usou_resumo": obras["tem_resumo"], "em_ingles": ingles})
    mapa["rotulo_tema"] = mapa["tema"].map(rotulos)
    mapa["comunidade"] = mapa["obra_id"].map(comunidade_das_obras(autorias, metricas)).astype("Int64")
    temas = mapa.groupby(["tema", "rotulo_tema"]).size().reset_index(name="n_obras")
    matriz = matriz_comunidades(vet, obras, autorias, metricas, comunidades, pares, ingles)

    mapa.to_parquet(PASTA / "mapa_semantico.parquet", index=False)
    temas.to_parquet(PASTA / "temas.parquet", index=False)
    matriz.to_parquet(PASTA / "matriz_comunidades.parquet", index=False)
    resumo = {"n_vocabulario": n_vocabulario, "variancia_svd": round(variancia, 4), "n_temas": cfg["n_temas"],
              "obras_outro_idioma": int((~ingles).sum()),
              "silhuetas": {k: round(s, 4) for k, s in silhuetas.items()},
              "obras_com_comunidade": int(mapa["comunidade"].notna().sum())}
    (PASTA / "temas_resumo.json").write_text(json.dumps(resumo, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Vocabulário: {n_vocabulario} termos · SVD: {variancia:.1%} da variância")
    print(f"Obras em outro idioma (fora dos temas): {resumo['obras_outro_idioma']}")
    print(f"Temas: {cfg['n_temas']} · silhueta {silhuetas.get(cfg['n_temas'], float('nan')):.3f} "
          f"(faixa {min(silhuetas.values()):.3f}–{max(silhuetas.values()):.3f})")
    print(f"Obras com comunidade: {resumo['obras_com_comunidade']} de {len(mapa)}")
    for t in temas.itertuples():
        print(f"  T{t.tema:<2} {t.n_obras:4d} obras  {t.rotulo_tema}")

if __name__ == "__main__":
    main()
