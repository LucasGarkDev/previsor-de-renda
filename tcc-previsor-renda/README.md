# Previsor de Renda — Mincer, CatBoost e modelo híbrido

Trabalho de Conclusão de Curso — Sistemas de Informação, Ifes Campus Colatina.

**Título:** Previsão de renda mensal no Brasil com aprendizado de máquina: comparação entre a equação de Mincer, CatBoost e um modelo híbrido.

O projeto estima a renda mensal do trabalho principal, em valores deflacionados, a partir de características educacionais, demográficas, ocupacionais e geográficas, com microdados da **PNAD anual compatibilizada (IBGE, edições de 1992 a 2014)**, obtidos na plataforma Base dos Dados (BigQuery). Inclui o pipeline de dados e modelagem, uma API FastAPI e uma interface React.

> A auditoria científica completa, com resultados, gráficos e evidências, está em [`docs/validacao_cientifica/`](docs/validacao_cientifica/). Comece por [`RELATORIO_CIENTIFICO_FINAL.md`](docs/validacao_cientifica/RELATORIO_CIENTIFICO_FINAL.md).

## Objetivos

- Comparar um modelo estrutural inspirado na equação de Mincer, o CatBoost V5 Global e um modelo híbrido (Mincer + CatBoost sobre os resíduos).
- Medir o ganho preditivo do aprendizado de máquina sobre a especificação econômica.
- Disponibilizar o modelo em uma aplicação web reprodutível.

## Resultados (conjunto de teste, n = 25.801)

| Modelo | R² log | R² original | RMSE (R$) | MAE (R$) | Smearing |
|---|---:|---:|---:|---:|---:|
| Média do treino (baseline) | −0,2058 | −0,0001 | 1.275,28 | 802,16 | — |
| Mincer estendido (estágio estrutural do híbrido) | 0,4415 | 0,3513 | 1.027,06 | 592,63 | 1,2539 |
| CatBoost V5 Global | 0,5913 | 0,4635 | 934,09 | 482,82 | 1,0000 |
| Híbrido V1 | 0,5889 | 0,4906 | 910,17 | 528,32 | 1,2539 |
| CatBoost V5, Duan consistente | 0,5913 | 0,4957 | 905,55 | 504,39 | 1,1688 |
| Híbrido V1, Duan consistente | 0,5889 | 0,4937 | 907,37 | 506,08 | 1,1739 |

Validação cruzada (5 folds agrupados por domicílio, R² log): CatBoost V5 0,5826 ± 0,0043; Híbrido 0,5805 ± 0,0047; Mincer 0,4395 ± 0,0063.

As quatro primeiras linhas da tabela são os valores do artigo, reproduzidos a partir dos artefatos. As duas últimas mostram que, com a mesma correção de retransformação, CatBoost V5 e híbrido têm desempenho equivalente na escala monetária. Validação cruzada, análise de resíduos, desempenho por faixa de renda, importância de variáveis e cobertura dos intervalos estão no relatório.

## Arquitetura

```
BigQuery (Base dos Dados) ──► ml_pipeline (extração, splits, treino, avaliação)
                                        │
                                        ▼ models/ (artefatos)
React + Vite (frontend) ──HTTP──► FastAPI (backend) ──► Mincer + CatBoost residual
        └──────── nginx (Docker) encaminha /predict e /health ────────┘
```

A API carrega o **modelo híbrido**: `models/mincer_hybrid_v1.pkl`, `models/catboost_residual_v1.cbm` e `models/smearing_hybrid_v1.pkl`.

## Tecnologias

Python 3.10 · pandas · scikit-learn · CatBoost 1.2.8 · FastAPI · Pydantic · Uvicorn · React 19 · Vite 7 · TypeScript · Docker Compose · nginx · Google BigQuery.

## Estrutura

```
tcc-previsor-renda/
├── backend/app/            API (main.py, api/, schemas/, services/, core/feature_builder.py)
├── backend/tests/          testes automatizados da API (unittest)
├── frontend/               interface React + Vite
├── ml_pipeline/src/
│   ├── config/             settings.py (fonte, filtros, alvo, split, quantis)
│   ├── data/               extração BigQuery e splits (extract_bigquery_merged_v3.py, make_splits_v3.py)
│   ├── features/           engenharia de atributos V6/V7
│   ├── models/             treino, avaliação, validação cruzada, intervalos, importâncias
│   └── validacao/          auditoria científica e análises complementares
├── models/                 artefatos (apenas os do híbrido são versionados)
├── data/processed/v3/      base V3 (não versionada)
├── docs/                   documentação, relatórios e validação científica
├── docker/, Dockerfile.*   contêineres
└── requirements*.txt       dependências
```

## Dados

- **Fonte:** `basedosdados.br_ibge_pnad.microdados_compatibilizados_pessoa` com junção à esquerda em `microdados_compatibilizados_domicilio` por `id_domicilio`.
- **Filtros:** idade ≥ 18 e `trabalhou_semana = '1'`; amostra aleatória de 200.000 registros.
- **Alvo:** `renda_mensal_ocupacao_principal_deflacionado`.
- **Preparação:** remoção de alvo nulo (175.455 registros) e recorte entre os percentis 1 e 99 (R$ 56 a R$ 9.466; 172.003 registros); 6 atributos derivados (idade², experiência aproximada e interações).
- **Divisão:** 70/15/15 estratificada por 5 quantis de renda, semente 42 → 120.402 / 25.800 / 25.801.
- **Período:** 19 edições entre 1992 e 2014, recuperadas do prefixo de `id_domicilio`.

Os arquivos de dados e o artefato do CatBoost V5 não são versionados; os hashes SHA-256 estão em `docs/validacao_cientifica/resultados/hashes_artefatos.csv`.

## Execução

### Ambiente

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-validacao.txt   # pipeline, treino e auditoria
# ou: pip install -r requirements.txt       # somente a API
```

### Backend

```bash
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
# Swagger: http://127.0.0.1:8000/docs
```

### Frontend

```bash
cd frontend
npm install
VITE_API_URL=http://127.0.0.1:8000 npm run dev   # http://localhost:5173
```

### Docker

```bash
docker compose up --build    # frontend em http://localhost:8080, API em http://localhost:8000
```

### Deploy no Render (plano gratuito)

O [`render.yaml`](../render.yaml) da raiz do repositório cria um único Web Service
gratuito a partir de [`Dockerfile.render`](Dockerfile.render). A imagem compila o
frontend e a própria API o serve na raiz (variável `FRONTEND_DIST`), junto com
`/predict`, `/health` e `/docs`, na mesma URL.

Para criar o serviço, abra
`https://dashboard.render.com/blueprint/new?repo=https://github.com/LucasGarkDev/previsor-de-renda`,
escolha a branch e clique em *Apply*. No plano gratuito, o serviço hiberna após
15 minutos sem acesso e leva cerca de 1 minuto para voltar.

Para testar a mesma imagem localmente:

```bash
docker build -f Dockerfile.render -t previsor-renda-render .
docker run -p 10000:10000 previsor-renda-render   # http://localhost:10000
```

### Uso da API

```bash
curl -s -X POST http://127.0.0.1:8000/predict \
  -H 'Content-Type: application/json' -d @sample_request.json
```

Resposta:

```json
{"renda_estimada": 1540.19,
 "intervalo_provavel": {"min": 500.3, "max": 4741.53},
 "erro_medio_modelo": 528.32,
 "observacao": "Estimativa gerada pelo modelo hibrido Mincer + CatBoost residual, ..."}
```

Entradas inválidas (por exemplo, idade < 18, categoria inexistente ou UF inválida) retornam HTTP 422.

### Treinamento e avaliação

```bash
python -m ml_pipeline.src.data.extract_bigquery_merged_v3   # consulta paga no BigQuery
python -m ml_pipeline.src.data.make_splits_v3
python -m ml_pipeline.src.models.train_catboost_v5_global   # sobrescreve models/
python -m ml_pipeline.src.models.train_hybrid_v1            # sobrescreve models/
python -m ml_pipeline.src.models.evaluate_catboost_v5_proper
python -m ml_pipeline.src.models.evaluate_hybrid_v1
```

### Auditoria científica

```bash
python -m ml_pipeline.src.validacao.auditoria_dados
python -m ml_pipeline.src.validacao.avaliacao_complementar
python -m ml_pipeline.src.validacao.auditoria_inferencia
python -m ml_pipeline.src.validacao.validacao_cruzada_complementar   # cerca de 1 h
python -m ml_pipeline.src.validacao.graficos
```

### Testes

```bash
python -m unittest discover -s backend/tests -t . -v
```

Passo a passo completo: [`docs/validacao_cientifica/GUIA_REPRODUCAO.md`](docs/validacao_cientifica/GUIA_REPRODUCAO.md).

## Reprodutibilidade

- Integridade do teste: `python -m ml_pipeline.src.debug.check_dataset_signature` → `9630ddbb831589d2dd50c586b7201ab5`.
- Sementes fixas (42) em divisão e modelos; a extração original (`ORDER BY RAND()`) não tem semente, por isso a reprodução depende dos arquivos persistidos.
- Versões exatas do ambiente da auditoria: `requirements-validacao.txt`.

## Limitações

- PNAD anual de 1992 a 2014 (não PNAD Contínua); valores em reais deflacionados pela base, não correntes.
- Ano não usado como atributo; sem pesos amostrais; caudas da renda excluídas (1% e 99%).
- Códigos de ocupação e de ramo de atividade disponíveis apenas para 1992–2001.
- Divisão não agrupada por domicílio (efeito medido nulo).
- Intervalos da aplicação são aproximações log-normais (cobertura de 93,1% para nominal de 95%).
- R² ≈ 0,59 em log: parte relevante da renda depende de fatores não observados.

## Uso responsável

As estimativas refletem associações estatísticas, incluindo desigualdades por sexo e cor ou raça presentes nos dados, e não efeitos causais. O sistema tem finalidade acadêmica e não deve ser usado para decisões sobre indivíduos, como concessão de crédito, contratação ou elegibilidade a benefícios.

## Trabalhos futuros

- Replicar com a PNAD Contínua recente e incluir o período como atributo.
- Usar pesos amostrais e divisão agrupada por domicílio.
- Padronizar a correção de smearing e calibrar intervalos com resíduos de validação.
- Busca sistemática de hiperparâmetros e análise de equidade entre grupos.
