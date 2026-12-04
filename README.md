# icmc-science-viz

**Análise visual de colaborações científicas no ICMC-USP (2010 a 2026)**

Conjunto de dados e aplicativo interativo sobre a produção científica do Instituto de Ciências Matemáticas e de
Computação da USP. Projeto da disciplina SCC0252 (Visualização Computacional). Autora: Amanda Bezerra da Costa.

## Questões de investigação

1. Quais comunidades de coautoria mais colaboram entre si, e quão coesas são?
2. Como as áreas evoluíram em volume e em impacto?
3. Quem faz a ponte entre grupos, e essas pessoas se destacam também em citações?
4. Os temas dos textos coincidem com as comunidades de coautoria?
5. Colaboração internacional e equipes maiores estão associadas a mais citações?
6. Que comunidades têm temas próximos, mas pouca coautoria?

## Dados

Fonte: [OpenAlex](https://openalex.org). Como a OpenAlex não registra o ICMC como instituição, as obras são
identificadas pelo texto da afiliação dos autores e cada autoria é validada por regras sobre o texto normalizado.

| Conteúdo | Quantidade |
|---|---:|
| Obras (artigos, revisões, conferências, capítulos e preprints) | 4.412 |
| Autores do ICMC | 1.962 |
| Autores na rede de coautoria | 906 |
| Comunidades de coautoria | 20 |

As tabelas processadas ficam em `data/processed/` (Parquet). As principais são `obras`, `autores`, `autorias`,
`metricas_autores`, `comunidades`, `mapa_semantico` e `matriz_comunidades`.

## Visualizações

Seis visualizações coordenadas, todas com tooltip, detalhes sob demanda e os dados em tabela:

- **Rede de coautoria** (Q1 e Q3)
- **Evolução das áreas**, um painel por área (Q2 e Q5)
- **Hierarquia de tópicos**, em treemap (Q2)
- **Ranking de autores-ponte** (Q3)
- **Mapa semântico das obras**, com TF-IDF, SVD e UMAP (Q4 e Q6)
- **Matriz entre comunidades** (Q1 e Q6)

Duas interações valem para todas as visões ao mesmo tempo:

- **Filtros globais:** anos, citações mínimas, campos e só obras internacionais.
- **Seleção ligada:** um clique ou laço em qualquer visão destaca as mesmas obras em todas as outras.

## Como executar

Requer Python 3.13.

```bash
pip install -r requirements.txt
python app/app.py
```

Abra http://127.0.0.1:8050. As tabelas processadas já estão no repositório, e o app funciona sem internet.

### Reproduzir os dados

A coleta precisa de uma chave gratuita da OpenAlex: copie `.env.example` para `.env` e preencha
`OPENALEX_API_KEY`.

```bash
python src/collect/collect_openalex.py      # coleta e une as variantes do nome do ICMC
python src/process/build_tables.py          # limpeza e novas variáveis
python src/process/build_network.py         # rede, comunidades e métricas de ponte
python src/process/build_temas.py           # mapa semântico, temas e matriz entre comunidades
python src/process/evidencias_q1_q3.py      # números das questões 1 a 3
python src/process/evidencias_q4_q6.py      # números das questões 4 a 6
```

## Estrutura

```
app/            aplicativo Dash (uma visualização por arquivo em app/views/)
src/collect/    coleta na OpenAlex e identificação do ICMC
src/process/    limpeza, rede, comunidades e mapa semântico
src/report/     geração de figuras
data/processed/ tabelas prontas para o app
tests/          teste da coordenação entre as visões
config.yaml     parâmetros de coleta, rede e mapa semântico
```
