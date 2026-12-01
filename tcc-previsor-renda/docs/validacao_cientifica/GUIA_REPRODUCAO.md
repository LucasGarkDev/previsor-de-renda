# Guia de reprodução

Todos os comandos são executados a partir de `tcc-previsor-renda/`, salvo indicação contrária. Os scripts usam caminhos relativos (`data/`, `models/`, `artifacts/`).

## 1. O que está versionado e o que não está

| Item | No GitHub? | Observação |
|---|---|---|
| Código do pipeline, backend, frontend, scripts de validação | Sim | |
| `models/catboost_residual_v1.cbm`, `models/mincer_hybrid_v1.pkl`, `models/smearing_hybrid_v1.pkl` | Sim | Modelo híbrido usado pela API (≈ 4,7 MB no total). Os dois `.pkl` passaram a ser versionados nesta auditoria |
| `requirements.txt`, `requirements-validacao.txt` | Sim | `requirements.txt` estava fora do repositório (o `.gitignore` da raiz ignora `*.txt`), o que impedia o build Docker a partir de um clone |
| `models/catboost_v5_global.joblib` (9,5 MB) e demais modelos experimentais | **Não** (`*.joblib` no `.gitignore`) | Necessário para reproduzir as métricas do CatBoost V5. Conferir com o SHA-256 em `resultados/hashes_artefatos.csv` |
| `data/processed/v3/*.parquet` (≈ 7,9 MB) | **Não** (`data/processed/` no `.gitignore`) | Necessário para qualquer avaliação. Conferir com os hashes |
| Resultados, gráficos e evidências da auditoria | Sim | `docs/validacao_cientifica/` |

Sem os arquivos não versionados, é possível executar a API e os testes que não dependem da base (os testes que leem a base são ignorados automaticamente). Para reproduzir as métricas, é preciso obter `data/processed/v3/` e `models/catboost_v5_global.joblib` com o autor.

## 2. Ambiente Python

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-validacao.txt   # versões exatas usadas na auditoria
# Para apenas executar a API (como no Docker): pip install -r requirements.txt
```

`requirements.txt` (Docker) fixa versões diferentes (scikit-learn 1.6.1, pandas 2.2.3, numpy 2.0.2) e não inclui `pyarrow`, `scipy` e `matplotlib`, necessários para o pipeline e a auditoria.

## 3. Conferir a integridade dos dados

```bash
python -m ml_pipeline.src.debug.check_dataset_signature
# Esperado: Shape (25801, 24) e "Dataset hash: 9630ddbb831589d2dd50c586b7201ab5"
sha256sum data/processed/v3/*.parquet models/catboost_v5_global.joblib models/*.cbm models/*hybrid*.pkl
```

## 4. Pipeline completo (opcional; não necessário para reproduzir as métricas)

> A extração executa uma consulta **paga** no BigQuery (projeto definido em `ml_pipeline/src/config/settings.py`, autenticação ADC do Google Cloud). Como usa `ORDER BY RAND()` sem semente, **uma nova extração gera outra amostra** e não reproduz os números do artigo. Para reproduzir o artigo, use os arquivos parquet originais.

```bash
python -m ml_pipeline.src.data.extract_bigquery_merged_v3   # gera data/processed/v3/pnad_merged_v3.parquet
python -m ml_pipeline.src.data.make_splits_v3               # feature engineering V6/V7, recorte 1%-99%, splits 70/15/15
```

Treinamento (ATENÇÃO: sobrescreve os artefatos em `models/`; faça cópia antes):

```bash
python -m ml_pipeline.src.models.train_catboost_v5_global   # models/catboost_v5_global.joblib
python -m ml_pipeline.src.models.train_hybrid_v1            # models/mincer_hybrid_v1.pkl, catboost_residual_v1.cbm, smearing_hybrid_v1.pkl
```

Observação: o V5 final foi treinado quando as partições ainda tinham 18 colunas (sem os atributos V6/V7). Retreinar hoje com `train_catboost_v5_global.py` usaria 22 atributos (equivalente ao V6). Para reproduzir o V5 exatamente, restrinja as colunas aos 16 atributos listados em `RELATORIO_CIENTIFICO_FINAL.md`, seção 6.2.

## 5. Reproduzir as métricas do artigo (sem retreinar)

```bash
python -m ml_pipeline.src.models.evaluate_catboost_v5_proper   # R² log 0,5913; R² 0,4635; RMSE 934,09; MAE 482,82
python -m ml_pipeline.src.models.evaluate_hybrid_v1            # R² log 0,5889; R² 0,4906; RMSE 910,17; MAE 528,32
```

A linha "Mincer" do artigo (0,4415; 0,3513; 1.027,06; 592,63) é o estágio estrutural do híbrido; é reproduzida por `avaliacao_complementar.py` (arquivo `resultados/comparacao_pareada_subconjunto.csv`). `evaluate_mincer_v1.py` avalia outro artefato (`artifacts/mincer_v1`) em um subconjunto de 16.419 empregados.

## 6. Auditoria e análises complementares

```bash
python -m ml_pipeline.src.validacao.auditoria_dados                 # ~10 s
python -m ml_pipeline.src.validacao.avaliacao_complementar          # ~1 min (12 núcleos)
python -m ml_pipeline.src.validacao.auditoria_inferencia            # ~5 s
python -m ml_pipeline.src.validacao.validacao_cruzada_complementar  # ~1 h; --protocolos A ou B para rodar só um
python -m ml_pipeline.src.validacao.graficos                        # ~30 s
```

Saídas em `docs/validacao_cientifica/resultados/` e `docs/validacao_cientifica/graficos/` (PNG 300 dpi e SVG). Nenhum desses scripts altera `models/` ou `data/`. A validação cruzada é determinística (sementes fixas), mas o tempo depende da máquina.

## 7. Aplicação

### Backend (FastAPI)

```bash
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
# Swagger: http://127.0.0.1:8000/docs
curl -s http://127.0.0.1:8000/health
curl -s -X POST http://127.0.0.1:8000/predict -H 'Content-Type: application/json' -d @sample_request.json
```

### Frontend (React + Vite)

```bash
cd frontend
npm install
VITE_API_URL=http://127.0.0.1:8000 npm run dev    # http://localhost:5173
npm run build                                    # gera frontend/dist
```

`VITE_API_URL` tem padrão `http://127.0.0.1:8000` (`frontend/src/api/predictApi.ts`).

### Docker Compose

```bash
docker compose up --build
# Frontend: http://localhost:8080 (nginx encaminha /predict e /health ao backend)
# Backend:  http://localhost:8000 (Swagger em /docs)
```

O `Dockerfile.backend` copia `models/`; os três artefatos do híbrido precisam estar presentes.

## 8. Testes

```bash
python -m unittest discover -s backend/tests -t . -v     # 14 testes da API
python -m backend.scripts.test_feature_builder           # script manual existente
python -m backend.scripts.test_prediction                # script manual existente
```

## 9. Capturas de tela

As capturas em `demonstracao/` foram geradas com Chrome headless via Chrome DevTools Protocol, com backend e frontend locais. Para refazer manualmente: subir backend e frontend (seção 7), abrir `http://localhost:5173`, manter os valores padrão do formulário, clicar em "Prever renda" e capturar a tela; depois abrir `http://127.0.0.1:8000/docs`.
