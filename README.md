# icmc-science-viz

**Análise visual de colaborações científicas no ICMC-USP (2010–2026)**

App interativo e conjunto de dados sobre a produção científica do Instituto de Ciências
Matemáticas e de Computação da USP (São Carlos): quem publica com quem, como as áreas de pesquisa
evoluem e quais autores fazem a ponte entre grupos diferentes.

Projeto da disciplina SCC0252 – Visualização Computacional (ICMC-USP).
Autora: Amanda Bezerra da Costa.

---

## Sobre o projeto

Cada artigo registra autores, afiliações, temas e citações, mas essa informação não é comumente vista
em conjunto. Este projeto reúne a produção do ICMC numa base única e a explora com visualizações
interativas e coordenadas para responder seis perguntas:

1. **Colaboração entre grupos** — quais comunidades de coautoria mais colaboram entre si, e quão coesas são?
2. **Evolução das áreas** — como as áreas e subáreas evoluíram em volume e em impacto?
3. **Autores-ponte** — quem liga grupos diferentes, e essas pessoas se destacam também em citações?
4. **Temas × comunidades** — os temas dos textos coincidem com as comunidades de coautoria? Onde divergem?
5. **Internacionalização e equipes** — colaboração internacional e equipes maiores estão associadas a mais citações?
6. **Colaboração potencial** — que comunidades têm temas próximos, mas pouca coautoria, e quem poderia ligá-las?

## Os dados

- **Fonte:** [OpenAlex](https://openalex.org), base aberta de metadados científicos, consultada pela API.
- **Como o ICMC é identificado:** a OpenAlex não tem o ICMC como instituição (só a USP inteira).
  Por isso, as obras são buscadas pelo **texto da afiliação** dos autores, com variantes do nome
  em português, inglês e sigla, com e sem acento. Depois, cada autoria é conferida por regras
  sobre o texto normalizado, que toleram erros comuns (acentos quebrados, hifenização,
  abreviações, nome antigo do instituto).
- **Escopo:** 2010–2026; artigos, revisões, trabalhos de conferência, capítulos de livro e preprints.

| Conteúdo | Quantidade |
|---|---:|
| Obras | 4.412 |
| Autores distintos | 6.012 |
| Autores do ICMC | 1.962 |
| Autores na rede de coautoria (componente principal) | 906 |
| Comunidades de coautoria (Louvain) | 20 |
| Domínios / campos / subcampos / tópicos | 4 / 23 / 150 / 648 |

**Tabelas processadas** (`data/processed/`, formato Parquet):

| Arquivo | Uma linha por… | Principais colunas |
|---|---|---|
| `obras.parquet` | obra | título, resumo, ano, tipo, citações, hierarquia de tópicos, nº de autores, colaboração internacional, citações normalizadas e por ano |
| `autorias.parquet` | par obra × autor | autor, posição, afiliação bruta, países, se a autoria é do ICMC |
| `autores.parquet` | autor | nº de obras, citações, primeiro e último ano, se é do ICMC |
| `arestas_coautoria.parquet` | par de autores do ICMC | nº de obras em conjunto e peso fracionário |
| `metricas_autores.parquet` | autor da rede | comunidade, grau, participação, intermediação, constraint de Burt, posição no desenho |
| `comunidades.parquet` | comunidade | tamanho, coesão, tópicos característicos (TF-IDF) |
| `pares_comunidades.parquet` | par de comunidades | nº de obras em conjunto |
| `topicos.parquet` | tópico | domínio > campo > subcampo > tópico, nº de obras |
| `mapa_semantico.parquet` | obra | posição no mapa semântico (UMAP), tema do texto, comunidade majoritária dos autores |
| `temas.parquet` | tema | tópicos característicos, nº de obras |
| `matriz_comunidades.parquet` | par de comunidades | obras em comum, coautoria normalizada, proximidade temática, potencial |

Arquivos de apoio: `cobertura.csv` (preenchimento de cada campo), `limpeza.json` (obras removidas
em cada etapa), `rede_resumo.json` (tamanho da rede e modularidade) e `autores_fragmentados.csv`
(nomes associados a mais de um identificador), `temas_resumo.json` (vocabulário, variância do SVD e
silhueta dos agrupamentos).

## As visualizações

O app reúne seis visualizações **coordenadas**. Cada uma tem tooltip, detalhes sob demanda e a opção
"Ver os dados em tabela".

| Visualização | Perguntas | Interações próprias |
|---|---|---|
| **Mapa semântico das obras** — obras com textos parecidos ficam próximas (TF-IDF + SVD + UMAP) | 4 e 6 | colorir por tema, comunidade ou campo; laço para selecionar |
| **Rede de coautoria** — cor e forma indicam a comunidade; tamanho, o nº de obras | 1 e 3 | zoom, busca por nome, clique ou laço para selecionar, colorir por métrica de ponte |
| **Matriz entre comunidades** — coautoria, proximidade temática e potencial entre pares de comunidades | 1 e 6 | escolher a métrica; clique na célula para selecionar |
| **Ranking de autores-ponte** — métrica de ponte e citações lado a lado | 3 e 6 | escolher a métrica e a ordenação; clique para selecionar |
| **Evolução das áreas** — um painel por área (small multiples) | 2 e 5 | nº de obras, % do ano ou citações; campo ou subcampo; escala; arrastar na horizontal para selecionar |
| **Hierarquia de tópicos** — treemap colorido por citações por ano | 2 | clicar para descer de nível e selecionar a área |

**Interações coordenadas** (valem para todas as visões ao mesmo tempo):

- **Filtros globais (dynamic query):** anos, citações mínimas, campos e "só obras internacionais".
  O filtro *remove* as obras de todas as visões.
- **Seleção ligada (brushing + linking):** um clique ou laço em qualquer visão seleciona um conjunto de
  obras, que é *destacado* em todas as outras (opacidade e contorno, não só cor). A barra do topo mostra
  de onde veio a seleção e quantas obras ela tem.

`python tests/teste_coordenacao.py` confere que cada fonte de seleção e cada filtro mudam pelo menos
duas visões.

**Acessibilidade:** a paleta foi validada para daltonismo, e nenhuma informação depende só da cor
(forma do marcador na rede, código da comunidade no ranking, título dos painéis na série temporal).
`src/report/simular_daltonismo.py` gera versões de uma imagem simulando protanopia, deuteranopia e
tritanopia.

## Como executar

### Instalação

Requer Python 3.13 (as versões das bibliotecas estão fixadas em `requirements.txt`).

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
```

### Abrir o app

As tabelas processadas já estão no repositório, então basta:

```bash
python app/app.py
```

e abrir http://127.0.0.1:8050. O app funciona sem internet.

### Reproduzir os dados do zero

A coleta precisa de uma chave gratuita da OpenAlex
([openalex.org/settings/api](https://openalex.org/settings/api)). Copie `.env.example` para `.env`
e preencha `OPENALEX_API_KEY`.

```bash
python src/collect/count_affiliation_variants.py --escopo   # quantas obras cada variante encontra
python src/collect/collect_openalex.py                       # coleta (com cache) e une as variantes
python src/collect/validate_affiliation.py                   # resumo e amostra para conferência manual
python src/process/build_tables.py                           # limpeza, novas variáveis, cobertura
python src/process/build_network.py                          # rede, comunidades e métricas de ponte
python src/process/build_temas.py                            # mapa semântico, temas e matriz entre comunidades
python src/process/evidencias_q1_q3.py                       # números que respondem às perguntas 1 a 3
python src/process/evidencias_q4_q6.py                       # números que respondem às perguntas 4 a 6
```

- A coleta guarda um cache por variante e por ano em `data/raw/` e pode ser interrompida e retomada.
- O consumo da API fica registrado em `data/raw/log_coleta.jsonl`.
- Com as mesmas versões de bibliotecas, o processamento gera sempre as mesmas tabelas (sementes fixas).

### Gerar imagens das visualizações

```bash
python src/report/gerar_figuras.py                     # todas, em tamanho de slide e de documento
python src/report/gerar_figuras.py --so v3_treemap     # só uma
python src/report/gerar_figuras.py --com-app           # inclui um print da tela inteira do app
```

Cada visualização é salva sozinha, em alta resolução, em `report/entrega1/figuras/individuais/`.

```bash
python src/report/gerar_prints_entrega2.py             # prints dos caminhos de exploração (perguntas 4 a 6)
```

Sobe o app, repete no navegador as seleções e filtros de cada análise e salva os prints (com a barra que mostra
a seleção) e as simulações de daltonismo das visões novas em `report/entrega2/prints/`.
O script usa o Microsoft Edge ou o Google Chrome (sem abrir janela) para gerar as imagens.

### Empacotar código e dados

```bash
python src/empacotar.py --nome <nome>      # gera dist/icmc-science-viz_<nome>.zip
```

O pacote leva o código, as tabelas processadas e o conjunto coletado, mas nunca o `.env`.

## Estrutura do repositório

```
icmc-science-viz/
├── app/                     app Dash
│   ├── app.py               ponto de entrada
│   ├── dados.py             carrega as tabelas e define cores das comunidades
│   ├── tema.py              aparência dos gráficos e tamanhos de exportação
│   ├── componentes.py       cartões, painéis de detalhes e tabelas
│   ├── estado.py            filtros e seleção como conjuntos de obras (funções puras)
│   ├── coordenacao.py       barra de filtros e o callback único da seleção ligada
│   └── views/               uma visualização por arquivo
├── src/
│   ├── collect/             consulta à OpenAlex e identificação do ICMC
│   ├── process/             limpeza, rede, comunidades, métricas, mapa semântico e temas
│   └── report/              imagens das visualizações e simulação de daltonismo
├── data/
│   ├── raw/                 cache da coleta (fora do git)
│   └── processed/           tabelas prontas para o app
├── tests/                   teste da coordenação entre as visões
├── report/                  imagens geradas
├── config.yaml              parâmetros de coleta, escopo, regras de afiliação, rede e mapa semântico
└── requirements.txt
```

## Ferramentas

Python · [Dash](https://dash.plotly.com) e [plotly.py](https://plotly.com/python/) (visualização) ·
pandas · NetworkX (rede, Louvain, centralidades) · scikit-learn (TF-IDF) · OpenAlex API.

## Limitações

- A identificação do ICMC depende do texto de afiliação: autores que declaram apenas
  "Universidade de São Paulo" não são reconhecidos naquela obra.
- Comunidades encontradas pelo algoritmo refletem padrões de coautoria, não grupos de pesquisa formais.
- A cobertura e a classificação temática dependem da OpenAlex; 2026 está incompleto e as citações
  de obras recentes ainda estão crescendo.
