import itertools
from collections import Counter
from dados import AUTORIAS, METRICAS, OBRAS

FILTROS_PADRAO = {"anos": [int(OBRAS["ano"].min()), int(OBRAS["ano"].max())], "min_citacoes": 0,
                  "campos": [], "so_internacional": False}

AUTORIAS_REDE = AUTORIAS.loc[AUTORIAS["autor_id"].isin(METRICAS["autor_id"]), ["obra_id", "autor_id"]].drop_duplicates()
OBRAS_DO_AUTOR = AUTORIAS_REDE.groupby("autor_id")["obra_id"].apply(set).to_dict()
AUTORES_DA_OBRA = AUTORIAS_REDE.groupby("obra_id")["autor_id"].apply(set).to_dict()
COMUNIDADE_DO_AUTOR = METRICAS.set_index("autor_id")["comunidade"].to_dict()
COMUNIDADES_DA_OBRA = {obra: frozenset(COMUNIDADE_DO_AUTOR[a] for a in autores)
                       for obra, autores in AUTORES_DA_OBRA.items()}

def obras_filtradas(filtros):
    f = {**FILTROS_PADRAO, **(filtros or {})}
    o = OBRAS[OBRAS["ano"].between(*f["anos"]) & (OBRAS["citacoes"] >= f["min_citacoes"])]
    if f["campos"]:
        o = o[o["campo"].isin(f["campos"])]
    if f["so_internacional"]:
        o = o[o["internacional"]]
    return set(o["obra_id"])

def obras_de_autores(autores):
    return set().union(*(OBRAS_DO_AUTOR.get(a, set()) for a in autores))

def autores_de_obras(obras):
    return set().union(*(AUTORES_DA_OBRA.get(o, set()) for o in obras))

def obras_das_comunidades(a, b):
    return {o for o, coms in COMUNIDADES_DA_OBRA.items() if a in coms or b in coms}

def pares_de_comunidades(obras):
    contagem = Counter()
    for obra in obras:
        presentes = sorted(COMUNIDADES_DA_OBRA.get(obra, ()))
        for a, b in itertools.combinations_with_replacement(presentes, 2):
            if a != b or len(presentes) == 1:
                contagem[(a, b)] += 1
    return contagem

def selecionadas(selecao, visiveis, ignorar_origem=None):
    if not selecao or selecao.get("origem") == ignorar_origem:
        return None
    return set(selecao["obras"]) & visiveis
