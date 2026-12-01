# Relatório científico final — auditoria, validação e resultados

**Trabalho:** Previsão de renda mensal no Brasil com aprendizado de máquina: comparação entre a equação de Mincer, CatBoost e um modelo híbrido
**Instituição:** Ifes — Campus Colatina, Sistemas de Informação
**Data desta auditoria:** 01/12/2026
**Repositório:** `tcc-previsor-renda/` (backend FastAPI, frontend React, pipeline Python)

Este documento é autossuficiente: reúne a metodologia efetivamente implementada, os resultados originais, os resultados recomputados e as análises complementares, com a indicação da evidência de cada informação. Valores marcados como **não confirmado** não puderam ser comprovados no repositório.

---

## 0. Sumário executivo

1. **Os números do artigo são reproduzíveis.** Com os artefatos persistidos, as métricas de teste do CatBoost V5 (R² log 0,5913; R² 0,4635; RMSE R$ 934,09; MAE R$ 482,82) e do Híbrido V1 (0,5889; 0,4906; R$ 910,17; R$ 528,32) foram reproduzidas até a quarta casa decimal, sobre o mesmo conjunto de teste (25.801 registros; hash de conteúdo `9630ddbb831589d2dd50c586b7201ab5`, idêntico ao documentado).
2. **A linha "Mincer" do artigo** (0,4415; 0,3513; R$ 1.027,06; R$ 592,63) corresponde ao **estágio estrutural do modelo híbrido** (OLS com anos de estudo, experiência aproximada, idade², sexo, região e carteira), avaliado no teste completo — não ao artefato `artifacts/mincer_v1`, que foi avaliado apenas em 16.419 empregados.
3. **A base não é a PNAD Contínua.** A consulta usa `basedosdados.br_ibge_pnad.microdados_compatibilizados_pessoa/domicilio`, isto é, a **PNAD anual compatibilizada**. O ano da pesquisa, recuperado do prefixo de `id_domicilio` (validação de 100% pelo código de UF), cobre **19 edições entre 1992 e 2014**.
4. **Nenhum vazamento invalida as métricas de teste.** O teste não participa do treinamento nem do early stopping; `id_domicilio` e a variável-alvo não são atributos dos modelos finais; a sobreposição de domicílios entre treino e teste (4,4% das linhas) não altera as métricas.
5. **A vantagem do híbrido na escala original decorre do fator de smearing.** O CatBoost V5 foi avaliado sem correção (fator 1,0) e o híbrido com 1,2539, calculado com resíduos do estágio linear. Com a correção de Duan aplicada consistentemente, CatBoost V5 (R² 0,4957; RMSE R$ 905,55) e Híbrido (0,4937; R$ 907,37) ficam praticamente empatados.
6. **Baselines:** prever a média do treino resulta em R² ≈ 0 e RMSE R$ 1.275,28; os modelos reduzem o RMSE em 27–29% e o MAE em 34–40%.
7. **Validação cruzada:** a replicação reproduz exatamente os valores originais (0,5816 ± 0,0047 e 0,5807 ± 0,0051). Com folds agrupados por domicílio e a especificação final, CatBoost V5 = 0,5826 ± 0,0043 e Híbrido = 0,5805 ± 0,0047 em R² log; o CatBoost supera o híbrido nos 5 folds.
8. **A aplicação web usa o modelo híbrido**, e havia divergências de codificação entre treino e inferência (raça/cor, posição na ocupação, escolaridade). Corrigidas em commit separado; as métricas científicas não são afetadas.

---

## 1. Origem e composição dos dados

### 1.1 Fonte, plataforma e consulta

| Item | Valor | Status | Evidência |
|---|---|---|---|
| Fonte | IBGE — Pesquisa Nacional por Amostra de Domicílios (PNAD **anual**), microdados compatibilizados | Confirmado | `ml_pipeline/src/config/settings.py` (`BQ_DATASET_PNAD = "br_ibge_pnad"`) |
| Plataforma | Base dos Dados, via Google BigQuery | Confirmado | `extract_bigquery_merged_v3.py` |
| Tabelas | `basedosdados.br_ibge_pnad.microdados_compatibilizados_pessoa` (≈ 7,7 milhões de linhas) `LEFT JOIN` `microdados_compatibilizados_domicilio` (≈ 1,9 milhão) por `id_domicilio` | Confirmado | consulta reconstruída em `resultados/consulta_sql_extracao_v3.sql`; tamanhos em `docs/referencias/bigquery/br_ibge_pnad.md` |
| Filtros na consulta | `idade >= 18` e `trabalhou_semana = '1'` | Confirmado | idem |
| Amostragem | `ORDER BY RAND() LIMIT 200000` (aleatória simples, **sem semente**, **sem pesos amostrais**) | Confirmado | idem |
| Data da extração V3 | 20/02/2026 (data de modificação de `pnad_merged_v3.parquet`) | Não confirmado (apenas metadado do arquivo) | sistema de arquivos |

Consulta efetivamente montada pelo código:

```sql
SELECT p.id_domicilio, p.anos_estudo, p.ultimo_grau_frequentado, p.sabe_ler_escrever, p.idade,
       p.sexo, p.raca_cor, p.trabalhou_semana, p.ocupacao_semana, p.atividade_ramo_negocio_semana,
       p.posicao_ocupacao, p.possui_carteira_assinada, p.horas_trabalhadas_semana, p.sigla_uf,
       p.id_regiao AS regiao, d.zona_urbana, d.regiao_metropolitana,
       p.renda_mensal_ocupacao_principal_deflacionado
FROM `basedosdados.br_ibge_pnad.microdados_compatibilizados_pessoa` p
LEFT JOIN `basedosdados.br_ibge_pnad.microdados_compatibilizados_domicilio` d
  ON p.id_domicilio = d.id_domicilio
WHERE p.idade >= 18 AND p.trabalhou_semana = '1'
ORDER BY RAND()
LIMIT 200000
```

### 1.2 Período de referência

- A consulta não seleciona a coluna `ano` (o relatório de progresso V8 afirma que a tabela "não possui colunas temporais"; na verdade, a tabela possui `ano`, mas não `trimestre`, coluna exclusiva da PNAD Contínua — por isso a consulta V8 com `p.trimestre` falhou).
- O ano foi **recuperado** do prefixo de `id_domicilio` (15 dígitos: `AAAA` + UF; 13 dígitos: `AA` + UF). A validação cruzada com `sigla_uf` dá 98,62% de concordância; as 2.763 discordâncias são todas código 17 (Tocantins) rotulado como `GO`, regra da base compatibilizada (TO criado em 1988). Considerando essa regra, a concordância é de 100%.
- Anos presentes: **1992, 1993, 1995, 1997, 1998, 1999, 2001–2009, 2011–2014**. Ausentes: 1994 (pesquisa não realizada), 2000 e 2010 (anos censitários). Os 10.144 registros de 2015 têm o alvo deflacionado 100% nulo e foram eliminados.
- A ausência do ano entre os atributos **não impediu** a identificação temporal da amostra, mas impediu que os modelos usassem o tempo (ver seção 8.5).
- **Referência monetária:** a documentação do esquema da tabela de domicílios descreve o deflator como "base outubro de 2012"; a coluna-alvo é descrita como "Valor deflacionado". Status: **parcialmente confirmado** (a base do deflator não está explícita na tabela de pessoas).
- Data de extração (fev/2026) ≠ período de referência (1992–2014).

### 1.3 Contagens

| Etapa | Registros | Evidência |
|---|---:|---|
| Extraídos do BigQuery | 200.000 | `pnad_merged_v3.parquet` |
| Com alvo não nulo | 175.455 (24.545 nulos, dos quais 10.144 de 2015) | `resultados/contagens_pipeline.csv` |
| Após recorte 1%–99% do alvo (R$ 56,00 a R$ 9.466,00) | 172.003 (3.452 removidos) | idem |
| Treino (70%) | 120.402 | `train.parquet` |
| Validação (15%) | 25.800 | `validation.parquet` |
| Teste (15%) | 25.801 | `test.parquet` |

- Colunas: 18 na extração (identificador + 16 atributos + alvo); 24 após a engenharia de atributos (+6 derivados).
- Atributos efetivamente usados: CatBoost V5 = 16; estágio Mincer do híbrido = 6; CatBoost residual = 22; Mincer V1 (artefato não reportado) = 6.
- **Variável-alvo:** `renda_mensal_ocupacao_principal_deflacionado` — rendimento mensal da ocupação principal, em reais deflacionados. Estatísticas no treino: média R$ 1.113,57; mediana R$ 705,00.

---

## 2. Preparação e limpeza dos dados

| Procedimento | Implementação efetiva | Justificativa | Evidência no código |
|---|---|---|---|
| Filtro etário | `idade >= 18` na consulta; sem limite superior (idade máxima no treino: 111) | População adulta | `extract_bigquery_merged_v3.py` (`MIN_AGE = 18`) |
| Filtro de atividade | `trabalhou_semana = '1'` (o filtro `ocupacao_semana = 1` da V1 foi removido por ser incorreto) | Pessoas que trabalharam na semana de referência | idem; docstring "Remove filtro incorreto ocupacao_semana = 1" |
| Rendimentos nulos | Eliminados implicitamente pelo filtro de quantis (comparações com NaN são falsas) | Alvo indefinido | `make_splits_v3.py` |
| Rendimentos ≤ 0 | Não ocorrem (mínimo extraído: R$ 1,00); o recorte inferior elimina valores < R$ 56,00 | Log indefinido em 0 | idem |
| Outliers | Remoção fora dos quantis 1% e 99% do alvo, calculados na base inteira | Reduzir influência de valores extremos | `settings.py` (`LOWER/UPPER_INCOME_QUANTILE`) |
| Ausentes — numéricos (V5) | Preenchidos com −999 | CatBoost separa o valor sentinela | `train_catboost_v5_global.py` |
| Ausentes — categóricos (V5 e residual) | `astype(str)`: nulos viram as categorias textuais `"None"`/`"nan"` | Categoria explícita de ausência | `train_catboost_v5_global.py`, `train_hybrid_v1.py` |
| Ausentes — estágio Mincer | `SimpleImputer` mediana (anos_estudo 8; experiência 21; idade² 1.225) e moda; `None` em carteira permanece como categoria | Pipeline ajustado só no treino | `train_hybrid_v1.py`; artefato |
| Categóricas | CatBoost: tratamento nativo (estatísticas ordenadas de alvo); Mincer: one-hot com `drop="first"` | Evitar codificação manual / colinearidade | idem |
| Transformação do alvo | V5: `log1p(y)`; híbrido e Mincer: `log(y)` | Assimetria à direita; estabilização da variância | `settings.py` (`USE_LOG1P = True`); `train_hybrid_v1.py` |
| Retransformação | `exp(ŷ_log) × fator de smearing` | Correção do viés de retransformação (Duan) | scripts de avaliação |
| Exclusão de identificadores | `id_domicilio` removido de V5 e do híbrido | Evitar memorização domiciliar (*proxy leakage* observado na V2) | scripts de treino |
| Exclusão de atributos de vazamento | Nenhuma outra renda extraída; contrato de dados exclui renda domiciliar, bens e transferências | Evitar vazamento por variáveis de renda | `docs/data_contract.md`; consulta SQL |

---

## 3. Engenharia de atributos

Aplicada linha a linha em `make_splits_v3.py` (funções V6 e V7):

| Atributo | Fórmula | Arquivo |
|---|---|---|
| `idade_quadrado` | idade² | `feature_engineering_v6.py` |
| `experiencia_aprox` | max(0, idade − anos_estudo − 6) | idem |
| `idade_x_estudo` | idade × anos_estudo | idem |
| `estudo_x_horas` | anos_estudo × horas_trabalhadas_semana | `feature_engineering_v7.py` |
| `estudo_x_carteira` | anos_estudo × 1{carteira = "1"} (nula → 0) | idem |
| `idade_x_horas` | idade × horas_trabalhadas_semana | idem |

Os atributos derivados são usados pelo estágio Mincer (idade², experiência) e pelo CatBoost residual (todos). **O CatBoost V5 não os usa**: foi treinado às 15h43 de 20/02/2026, antes da regeração das partições com os atributos V6/V7 (16h31). A regeração não alterou as linhas: as métricas de validação gravadas no artefato V5 (RMSE R$ 919,2460; MAE R$ 476,0058; R² 0,455873) são reproduzidas exatamente com o `validation.parquet` atual.

---

## 4. Divisão dos conjuntos

| Item | Valor | Evidência |
|---|---|---|
| Proporções | 70% / 15% / 15% | `settings.py` |
| Quantidades | 120.402 / 25.800 / 25.801 | arquivos parquet |
| Método | `train_test_split` em duas etapas (treino × temporário; validação × teste) | `make_splits_v3.py` |
| Estratificação | Por faixa de renda: `pd.qcut(alvo, q=5)` (5 quantis), aplicada nas duas etapas | idem |
| Semente | `RANDOM_SEED = 42` | `settings.py` |
| Agrupamento por domicílio | **Não aplicado** (`GROUP_COLUMN` definido, mas não usado) | `make_splits_v3.py` |
| Teste fixo | Partição determinística (mesma semente e estratificação); reprodução exata das métricas de validação do V5 confirma a identidade das linhas | seção 3 |

Hashes (arquivo SHA-256 e hash de conteúdo pandas, mesmo procedimento de `debug/check_dataset_signature.py`):

| Arquivo | Linhas × colunas | MD5 de conteúdo | SHA-256 do arquivo |
|---|---|---|---|
| `pnad_merged_v3.parquet` | 200.000 × 18 | `921c4dbd1a6b3f8530ca183db1022fa3` | `18383bd38176365492c93631e426714fe1d085172f1e8bf3240831f52dfea91d` |
| `train.parquet` | 120.402 × 24 | `9ad102953dc68f7aa98500e731585464` | `aee1cb627cc656fac47d3776ec756da4c3dfa7173bfd6fbe7ccd021052469285` |
| `validation.parquet` | 25.800 × 24 | `28e13e755d9a0838955e970e798849d2` | `59d02af8ca33c1daea1751b57921792268a57b1fdd161abc0040c8555203991e` |
| `test.parquet` | 25.801 × 24 | `9630ddbb831589d2dd50c586b7201ab5` (= documentado) | `efd33377ae8a75f5d671538a035e314c5be3c4ef9034eb1cfd6c3e1b28601210` |

Distribuição por ano: os três conjuntos contêm todas as 19 edições em proporções semelhantes (`resultados/distribuicao_anos.csv`).

---

## 5. Atributos dos modelos

Legenda de modelos: **V5** = CatBoost V5 Global; **M** = estágio Mincer do híbrido (linha "Mincer" do artigo); **R** = CatBoost residual do híbrido.

| Atributo | Significado | Tipo | Origem | Transformação | Modelos | Inferência (API) |
|---|---|---|---|---|---|---|
| anos_estudo | Anos de estudo (0–17) | inteiro | pessoa | — | V5, M, R | Sim |
| ultimo_grau_frequentado | Último curso frequentado (1–9; 4 fundamental, 5 médio, 6 superior, 7 pós) | categórico | pessoa | texto | V5, R | Sim (mapeamento corrigido) |
| sabe_ler_escrever | Alfabetizado (0/1) | categórico | pessoa | texto | V5, R | Sim |
| idade | Idade em anos | inteiro | pessoa | — | V5, R | Sim (18–100) |
| sexo | 0 = mulher, 1 = homem | categórico | pessoa | one-hot (M) | V5, M, R | Sim |
| raca_cor | 0 indígena, 2 branca, 4 preta, 6 amarela, 8 parda | categórico | pessoa | texto | V5, R | Sim (corrigido) |
| trabalhou_semana | Trabalhou na semana (constante "1" pelo filtro; importância 0) | categórico | pessoa | — | V5, R | Sim |
| ocupacao_semana | Código da ocupação (361 valores); preenchido só em 1992–2001 (68,4% nulo) | inteiro (tratado como numérico) | pessoa | −999 se nulo (V5) | V5, R | Divergente: API envia 1/0 |
| atividade_ramo_negocio_semana | Código do ramo de atividade (167 valores, 11–902); só 1992–2001 | inteiro (numérico) | pessoa | −999 se nulo (V5) | V5, R | Parcial: formulário aceita 11–25 |
| posicao_ocupacao | 1 empregado, 2 conta própria, 3 empregador | categórico | pessoa | texto | V5, R | Sim (corrigido) |
| possui_carteira_assinada | Carteira assinada (0/1; nula para não empregados, 36,8%) | categórico | pessoa | one-hot com categoria nula (M) | V5, M, R | Sim (corrigido) |
| horas_trabalhadas_semana | Horas semanais (1–98) | inteiro | pessoa | — | V5, R | Sim |
| sigla_uf | UF (26; TO agregado a GO) | categórico | pessoa | texto | V5, R | Sim (TO→GO) |
| regiao | Região (1 N, 2 NE, 3 SE, 4 S, 5 CO) | categórico | pessoa (`id_regiao`) | one-hot (M) | V5, M, R | Derivada da UF |
| zona_urbana | Urbano (0/1); nulo em 1992–1995 | categórico | domicílio | texto | V5, R | Sim |
| regiao_metropolitana | Região metropolitana (0/1) | inteiro | domicílio | — | V5, R | Sim |
| idade_quadrado | idade² | inteiro | derivado | — | M, R | Calculado |
| experiencia_aprox | max(0, idade − estudo − 6) | inteiro | derivado | — | M, R | Calculado |
| idade_x_estudo, estudo_x_horas, estudo_x_carteira, idade_x_horas | Interações | numérico | derivado | — | R | Calculado |

Não são atributos: `id_domicilio` (identificador; removido) e o alvo. Os 11 campos de domicílio do formulário (pessoas, cômodos, dormitórios, água, esgoto, lixo, iluminação, geladeira, TV, fogão, rádio) **não foram extraídos para a V3 e não são usados por nenhum modelo**. Observação metodológica: `ocupacao_semana` e `atividade_ramo_negocio_semana` são códigos nominais tratados como numéricos.

---

## 6. Modelos finais e hiperparâmetros

### 6.1 Mincer

- **Equação clássica (Mincer, 1974):** ln w = β₀ + β₁·S + β₂·X + β₃·X² + ε, com S = escolaridade e X = experiência.
- **Especificação reportada no artigo (estágio estrutural do híbrido):**
  ln y = β₀ + β₁·anos_estudo + β₂·experiencia_aprox + β₃·idade² + γ·homem + Σδ_r·região_r + θ₁·carteira₁ + θ₂·carteira_nula + ε
  - Diferenças em relação à forma clássica: usa **idade²** no lugar de experiência² e acrescenta sexo, região (referência: Norte) e carteira (referência: sem carteira; categoria "nula" para não empregados).
  - Regressão: mínimos quadrados ordinários (`LinearRegression`), **sem regularização**; one-hot com `drop="first"`.
  - Coeficientes: intercepto 4,2196; anos_estudo 0,1695; experiencia_aprox 0,0676; idade² −0,000668; homem 0,4456; Nordeste −0,2362; Sudeste 0,1360; Sul 0,1698; Centro-Oeste 0,1469; carteira 0,3454; carteira nula 0,2688.
  - Como experiência = idade − estudo − 6, o efeito de um ano adicional de estudo **com idade fixa** é β₁ − β₂ ≈ 0,102 (≈ 10,7%).
  - Smearing de Duan nos resíduos de treino: **1,2539**. RMSE dos resíduos (log, teste): 0,6688; MAE log 0,5125 (R² log 0,4415).
  - Artefato: `models/mincer_hybrid_v1.pkl` (SHA-256 `dabdc434…`).
- **Artefato alternativo não reportado:** `artifacts/mincer_v1/` — OLS com experiência e experiência² + sexo, carteira e região, treinado e avaliado somente com carteira não nula (empregados). Retorno da escolaridade 0,1060; smearing 1,1788. Em 16.419 empregados do teste: R² log 0,4763; R² 0,3637; RMSE R$ 806,15; MAE R$ 449,71.

### 6.2 CatBoost V5 Global

| Parâmetro | Valor (lido do artefato) |
|---|---|
| iterations (limite) | 2.000 |
| árvores efetivas | **1.982** (melhor iteração 1.981; early stopping não acionado) |
| depth | 8 |
| learning_rate | 0,03 |
| loss_function / eval_metric | RMSE / RMSE |
| random_seed | 42 |
| l2_leaf_reg | 3 (padrão) |
| early_stopping_rounds | 100 (`od_type = Iter`, `od_wait = 100`), `use_best_model = True` |
| bootstrap | MVS, subsample 0,8 |
| border_count / grow_policy | 254 / SymmetricTree |
| one_hot_max_size / max_ctr_complexity | 2 / 4 |
| nan_mode | Min |
| cat_features (10) | ultimo_grau_frequentado, sabe_ler_escrever, sexo, raca_cor, trabalhou_semana, posicao_ocupacao, possui_carteira_assinada, sigla_uf, regiao, zona_urbana |
| alvo | log1p(renda) |
| smearing armazenado | **1,0** (correção desativada: `ENABLE_SMEARING = False`) |
| RMSE de validação (escala log1p) | 0,5667 (treino 0,5456) |
| desvio padrão residual (log, teste) | 0,5720 |
| artefato | `models/catboost_v5_global.joblib` (9,5 MB; SHA-256 `f0d45590…`) |

- Critério de seleção: melhor versão global entre V4–V7 em R² log (V6, com 22 atributos e 1.992 árvores, obteve R² log 0,5898 no teste). Métricas de validação do V5: RMSE R$ 919,25; MAE R$ 476,01; R² 0,4559.
- Hiperparâmetros fixados manualmente; não há registro de busca sistemática para a V5 (houve uma grade de depth × learning_rate na fase V1).

### 6.3 Híbrido V1 (Mincer + CatBoost residual)

| Item | Implementação |
|---|---|
| Estágio linear | Seção 6.1, ajustado em log(y) no treino |
| Resíduos | r = log(y) − Mincer(x), **dentro da amostra** de treino; na validação, com o Mincer do treino |
| Estágio residual | CatBoostRegressor: iterations 1.000 → **1.000 árvores** (melhor iteração 999: atingiu o limite), depth 8, learning_rate 0,05, RMSE, seed 42, l2_leaf_reg 3, early stopping 100 na validação, MVS 0,8, 22 atributos (10 categóricos) |
| Combinação | ŷ_log = Mincer(x) + Residual(x); ŷ = exp(ŷ_log) × 1,2539 |
| Smearing | 1,2539 = média de exp(resíduos do **estágio Mincer**) — o fator de Duan dos resíduos finais seria 1,1739 |
| Desvio padrão residual | 0,5737 (log, teste); 0,5697 (validação) |
| Artefatos | `models/mincer_hybrid_v1.pkl`, `models/catboost_residual_v1.cbm` (SHA-256 `c45e7f9a…`), `models/smearing_hybrid_v1.pkl` |
| Uso | **É o modelo carregado pela API** (`backend/app/services/model_loader.py`) |

---

## 7. Protocolo de treinamento e avaliação

1. Treinamento no conjunto de treino (120.402).
2. Early stopping e escolha do melhor número de árvores no conjunto de validação (25.800).
3. Avaliação única no conjunto de teste (25.801): R², RMSE e MAE em log e em reais (após retransformação).
4. Validação cruzada em 5 folds sobre o treino: replicação do protocolo original e protocolo corrigido com folds agrupados por domicílio (seção 10).

---

## 8. Resultados

### 8.1 Resultados originais (artigo) e reprodução

| Modelo | R² log | R² original | RMSE (R$) | MAE (R$) | RMSE log | MAE log | Reprodução |
|---|---:|---:|---:|---:|---:|---:|---|
| Mincer (estágio estrutural) | 0,4415 | 0,3513 | 1.027,06 | 592,63 | 0,6688 | 0,5125 | Exata |
| CatBoost V5 | 0,5913 | 0,4635 | 934,09 | 482,82 | 0,5721 | 0,4330 | Exata |
| Híbrido V1 | 0,5889 | 0,4906 | 910,17 | 528,32 | 0,5738 | 0,4346 | Exata |

Identidade RMSE² = (1 − R²)·Var(y) verificada para todos (Var(y) do teste = 1.626.207 R$²).

### 8.2 Sensibilidade ao fator de smearing

| Configuração | Fator | R² | RMSE (R$) | MAE (R$) |
|---|---:|---:|---:|---:|
| CatBoost V5 (artigo) | 1,0000 | 0,4635 | 934,09 | 482,82 |
| CatBoost V5, Duan (treino) | 1,1688 | 0,4957 | 905,55 | 504,39 |
| Híbrido (artigo) | 1,2539 | 0,4906 | 910,17 | 528,32 |
| Híbrido, Duan (resíduos finais de treino) | 1,1739 | 0,4937 | 907,37 | 506,08 |
| Híbrido sem correção | 1,0000 | 0,4610 | 936,25 | 483,92 |

Com tratamento equivalente, os dois modelos são indistinguíveis (diferenças < 0,003 em R²). Gráfico: `graficos/11_sensibilidade_smearing.png`.

### 8.3 Comparação pareada na população de empregados (subconjunto do Mincer V1, n = 16.419)

| Modelo | R² log | R² | RMSE (R$) | MAE (R$) |
|---|---:|---:|---:|---:|
| Mincer V1 (clássico, empregados) | 0,4763 | 0,3637 | 806,15 | 449,71 |
| CatBoost V5 | 0,6030 | 0,4855 | 724,93 | 370,35 |
| Híbrido V1 | 0,6003 | 0,4978 | 716,19 | 422,08 |

### 8.4 Baselines ingênuas (estatísticas do treino aplicadas ao teste)

| Previsão | R² log | R² | RMSE (R$) | MAE (R$) |
|---|---:|---:|---:|---:|
| Média do treino (R$ 1.113,57) | −0,2058 | −0,0001 | 1.275,28 | 802,16 |
| Mediana do treino (R$ 705,00) | −0,0033 | −0,1086 | 1.342,68 | 703,57 |
| exp(média de log) (R$ 741,25) | 0,0000 | −0,0907 | 1.331,78 | 704,75 |
| CatBoost V5 | 0,5913 | 0,4635 | 934,09 | 482,82 |
| Híbrido V1 | 0,5889 | 0,4906 | 910,17 | 528,32 |

Redução de RMSE em relação à média: 26,8% (V5) e 28,6% (híbrido); de MAE em relação à mediana: 31,4% (V5) e 24,9% (híbrido). Gráfico: `graficos/10_comparacao_baselines.png`.

### 8.5 Análise dos resíduos (teste)

| Estatística | CatBoost V5 | Híbrido V1 |
|---|---:|---:|
| Resíduo médio (R$; observado − previsto) | +176,88 | −60,49 |
| Resíduo mediano (R$) | −13,10 | −158,49 |
| Desvio padrão (R$) | 917,19 | 908,16 |
| Resíduo médio / mediano (log) | −0,008 / −0,023 | −0,006 / −0,020 |
| Desvio padrão (log) | 0,572 | 0,574 |
| Assimetria / curtose em excesso (log) | 0,08 / 1,25 | 0,08 / 1,24 |
| % superestimados | 51,8% | 68,7% |
| Breusch-Pagan (Koenker), escala R$ | LM = 2.512; p < 0,001 | LM = 3.026; p < 0,001 |
| Breusch-Pagan (Koenker), escala log | LM = 2,72; p = 0,099 | LM = 2,19; p = 0,139 |
| Jarque-Bera (log) | 1.715; p < 0,001 | 1.688; p < 0,001 |

Interpretação: na escala monetária há forte heterocedasticidade (o erro cresce com o valor previsto); na escala log ela não é significativa a 5%, o que justifica modelar o log. Os resíduos em log são aproximadamente simétricos, mas com caudas mais pesadas que a normal. O híbrido (fator 1,2539) superestima 68,7% dos casos; o V5 sem correção tem média positiva (subestima a média, como esperado para exp(E[log y])). Gráficos 04 e 05.

### 8.6 Desempenho por faixa de renda (quintis da renda observada no teste)

As faixas são os quintis da renda **observada** no teste (≈ 5.150 pessoas cada), mesma granularidade da estratificação. Erro com sinal = previsto − observado.

| Quintil (R$) | Renda média obs. | V5: previsto / MAE / erro com sinal | Híbrido: previsto / MAE / erro com sinal |
|---|---:|---|---|
| Q1 (56–380) | 243 | 403 / 180 / +160 | 505 / 269 / +262 |
| Q2 (380–596) | 490 | 630 / 208 / +140 | 788 / 327 / +298 |
| Q3 (596–857) | 709 | 808 / 242 / +99 | 1.008 / 364 / +299 |
| Q4 (857–1.488) | 1.116 | 1.063 / 367 / −53 | 1.327 / 437 / +212 |
| Q5 (1.488–9.466) | 3.076 | 1.842 / 1.421 / −1.234 | 2.305 / 1.248 / −772 |

Ambos os modelos comprimem a distribuição (regressão à média): superestimam as rendas baixas e subestimam fortemente as altas. O híbrido erra menos no quintil superior e mais nos quatro inferiores — consequência direta do fator 1,2539; com Duan consistente, as duas curvas praticamente coincidem (`resultados/desempenho_por_faixa_renda_smearing_duan.csv`). Decis no gráfico 06.

### 8.7 Desempenho por ano da pesquisa

O resíduo médio em log vai de −0,155 (2003) a +0,150 (2014) (V5; híbrido idêntico até a segunda casa). O R² log por ano cai de 0,58–0,68 (1992–2002) para 0,47–0,52 (2012–2014). Como o ano não é atributo, os modelos estimam uma renda "média do período" e subestimam rendas recentes (crescimento real da renda após 2005). Gráfico 12.

### 8.8 Importância das variáveis

Métodos: `PredictionValuesChange` (nativo do CatBoost, % do total), `LossFunctionChange` na validação e média de |SHAP| em 5.000 registros da validação.

| Posição | CatBoost V5 | % | CatBoost residual | % |
|---:|---|---:|---|---:|
| 1 | anos_estudo | 26,4 | horas_trabalhadas_semana | 14,6 |
| 2 | horas_trabalhadas_semana | 10,6 | posicao_ocupacao | 12,7 |
| 3 | idade | 9,4 | ocupacao_semana | 8,0 |
| 4 | sexo | 8,3 | sigla_uf | 7,5 |
| 5 | regiao | 7,7 | atividade_ramo_negocio_semana | 7,2 |
| 6 | posicao_ocupacao | 7,3 | anos_estudo | 6,9 |
| 7 | possui_carteira_assinada | 6,4 | idade_x_estudo | 5,8 |

No V5, escolaridade domina (coerente com a teoria do capital humano). No residual, depois de o estágio linear absorver escolaridade, experiência, sexo, região e carteira, a importância migra para horas, posição na ocupação, ocupação/ramo e UF — informação que o Mincer não contém. `trabalhou_semana` tem importância zero (constante). Importância preditiva não implica causalidade. Gráfico 07.

### 8.9 Intervalos de incerteza da aplicação

Fórmula da API (`predict_service.py`): [exp(ŷ_log − 1,96·0,5737)·1,2539 ; exp(ŷ_log + 1,96·0,5737)·1,2539]. O σ = 0,5737 é o desvio padrão dos resíduos do híbrido **no teste** (`prediction_interval_hybrid.py`).

| Variante | Cobertura no teste | Abaixo / acima | Largura mediana |
|---|---:|---|---:|
| Fórmula atual da API | 93,1% | 5,4% / 1,5% | R$ 2.544 |
| Sem smearing nos limites (σ = 0,5737) | 94,3% | 2,7% / 3,0% | R$ 2.029 |
| Sem smearing, σ da validação (0,5697) | 94,1% | 2,8% / 3,1% | R$ 2.009 |
| Quantis empíricos 2,5%–97,5% dos resíduos de validação | **95,0%** | 2,5% / 2,5% | R$ 2.186 |

O intervalo atual é uma aproximação log-normal baseada em resíduos, não um intervalo preditivo probabilisticamente calibrado: a multiplicação dos limites pelo smearing (que corrige a média, não quantis) desloca o intervalo para cima e torna a cobertura assimétrica; a cobertura condicional varia de 90,3% (quintil inferior da previsão) a 95,7%. Gráfico 13.

---

## 9. Auditoria de vazamento — síntese

Detalhes em `AUDITORIA_DATA_LEAKAGE.md`. Nenhum vazamento invalida as métricas finais. Problemas identificados: descrição incorreta da fonte (crítico para o texto), smearing inconsistente (crítico para a interpretação), CV original com `id_domicilio` e hiperparâmetros distintos (moderado), sobreposição de domicílios (baixo; efeito nulo medido), σ do intervalo estimado no teste (baixo), recorte de outliers antes da divisão (baixo).

---

## 10. Validação cruzada

**Resultados reportados originalmente** (scripts `cross_validate_catboost.py` e `cross_validate_hybrid.py`; 5 folds, R² log): CatBoost 0,5816 ± 0,0047; Híbrido 0,5807 ± 0,0051.

Características do protocolo original, verificadas no código: `KFold(5, shuffle=True, random_state=42)` sobre o treino (120.402); `id_domicilio` incluído como atributo categórico; CatBoost com 1.000 iterações, learning_rate 0,05, depth 8, sem early stopping e com os 22 atributos (portanto **não é a especificação exata do V5**, que usa 16 atributos, 2.000 iterações e learning_rate 0,03); imputação pela mediana antes dos folds; apenas R² log registrado; nenhum resultado por fold persistido.

**Replicação do protocolo original (protocolo A).** A execução fiel dos dois scripts reproduziu exatamente os valores reportados e acrescentou as métricas na escala monetária (média ± desvio padrão populacional dos 5 folds; `resultados/cv_resumo.csv`):

| Modelo (protocolo A) | R² log | R² (fator 1,0) | R² (Duan) | RMSE Duan (R$) | MAE Duan (R$) |
|---|---|---|---|---|---|
| CatBoost (script original) | **0,5816 ± 0,0047** | 0,4471 ± 0,0057 | 0,4766 ± 0,0089 | 895,69 ± 12,01 | 494,88 ± 6,28 |
| Híbrido (script original) | **0,5807 ± 0,0051** | 0,4476 ± 0,0063 | 0,4732 ± 0,0075 | 898,65 ± 13,93 | 491,96 ± 5,02 |

Com o fator do híbrido calculado como no código original (resíduos do estágio Mincer, ≈ 1,2539), o protocolo A dá R² 0,4716 ± 0,0116, RMSE R$ 899,92 e MAE R$ 524,63.

**Protocolo corrigido (protocolo B).** `GroupKFold(5, shuffle=True, random_state=42)` por `id_domicilio` (nenhum domicílio em treino e validação do mesmo fold), `id_domicilio` excluído e especificação idêntica à dos modelos finais: CatBoost V5 com 16 atributos, alvo log1p, 1.982 iterações, learning_rate 0,03; híbrido com o mesmo estágio linear e CatBoost residual de 1.000 iterações e learning_rate 0,05; fatores de smearing estimados só na parte de treino de cada fold.

| Modelo (protocolo B) | R² log | R² (fator 1,0) | R² (Duan) | RMSE Duan (R$) | MAE Duan (R$) | Fator médio |
|---|---|---|---|---|---|---:|
| Mincer estrutural | 0,4395 ± 0,0063 | — | 0,3493 ± 0,0070 | 998,94 ± 5,72 | 584,28 ± 2,99 | 1,2539 |
| CatBoost V5 | **0,5826 ± 0,0043** | 0,4479 ± 0,0078 | **0,4790 ± 0,0098** | **893,82 ± 5,30** | **499,75 ± 2,76** | 1,1669 |
| Híbrido V1 (Duan dos resíduos finais) | 0,5805 ± 0,0047 | 0,4469 ± 0,0087 | 0,4771 ± 0,0097 | 895,40 ± 5,09 | 501,30 ± 2,92 | 1,1710 |
| Híbrido V1 (fator como implementado) | 0,5805 ± 0,0047 | — | 0,4724 ± 0,0103 | 899,45 ± 4,76 | 523,80 ± 3,03 | 1,2539 |

R² log por fold (protocolo B): CatBoost V5 = 0,5810; 0,5828; 0,5779; 0,5806; 0,5905. Híbrido = 0,5783; 0,5806; 0,5758; 0,5783; 0,5893. O CatBoost V5 supera o híbrido **em todos os 5 folds** (diferenças de 0,0012 a 0,0027; média 0,0021).

Na população de empregados (subconjunto com carteira definida), o protocolo B dá: Mincer V1 R² log 0,4830 ± 0,0068 (R² 0,3658); CatBoost V5 0,6018 ± 0,0067 (R² 0,5044); híbrido 0,5992 ± 0,0072 (R² 0,5016).

**Conclusões da validação cruzada.**
1. Os valores originais de CV estão corretos para o protocolo original.
2. Incluir `id_domicilio` e não agrupar por domicílio **não inflou** a CV: o protocolo corrigido dá valores iguais ou ligeiramente maiores (0,5826 vs 0,5816). O identificador apenas reduziu os resíduos dentro da amostra (fator de Duan do híbrido 1,120 no protocolo A vs 1,171 no B), sem ganho fora da amostra.
3. A ordenação CatBoost V5 ≥ Híbrido ≫ Mincer é estável entre folds; a vantagem do CatBoost é pequena (≈ 0,002 em R² log), mas consistente.
4. Com retransformação consistente, os dois modelos também empatam na escala monetária (0,4790 vs 0,4771), confirmando o resultado da seção 8.2.
5. O R² log de teste (0,5913) está no limite superior do intervalo média ± 2 desvios da CV (0,5826 ± 0,0086), coerente com o fato de o modelo final usar 25% mais dados de treino e parada antecipada.

Gráfico: `graficos/08_validacao_cruzada.png`.

---

## 11. Validação do sistema

- **Modelo carregado pela API:** híbrido V1 (`mincer_hybrid_v1.pkl` + `catboost_residual_v1.cbm` + `smearing_hybrid_v1.pkl`).
- **Endpoint:** `POST /predict` (e `GET /health`). Requisição JSON com 28 campos (`backend/app/schemas/predict.py`; exemplo em `sample_request.json`); resposta `{renda_estimada, intervalo_provavel{min,max}, erro_medio_modelo, observacao}`. Validação por Pydantic (idade 18–100, anos de estudo 0–17, horas 0–100, categorias literais); UF inválida → 422.
- **Transformação inversa:** `exp(Mincer + Residual) × 1,2539`. `erro_medio_modelo` é a constante 528,32 (MAE de teste).
- **Correspondência treino × inferência:** divergências de codificação encontradas e corrigidas (raça/cor, posição na ocupação, último curso frequentado, carteira para não empregados, TO→GO). Efeito no perfil padrão do formulário: R$ 2.612,78 → R$ 1.381,03. Permanecem: `ocupacao_semana` tratada como booleano (efeito de −3,7% a +1,5% ao enviá-la nula); 11 campos de domicílio sem uso.
- **Testes automatizados** (`backend/tests/test_api.py`, 14 testes, `python -m unittest discover -s backend/tests -t . -v`): saúde, requisição válida com previsão finita e positiva, idade inválida (422), campo ausente (422), categoria inválida (422), UF inexistente (422), todas as 27 UFs × 4 posições, consistência API × inferência direta, cobertura do esquema de 22 atributos, códigos semânticos, carteira nula para não empregados, TO→GO, códigos presentes na base. Resultado: **14/14 aprovados**.
- **Evidências autênticas** (`demonstracao/`): tela inicial, formulário preenchido, resultado (R$ 1.381,03; faixa R$ 448,60–4.251,53), Swagger, respostas JSON de `/health`, `/predict` válido e inválido (422). Capturadas com Chrome headless em 01/12/2026 (backend na porta 8010 e frontend Vite na 5174).
- O texto `observacao` da API passou a informar que os valores são deflacionados pela própria base (1992–2014) e não equivalem a reais correntes.

---

## 12. Limitações

1. Dados da PNAD anual 1992–2014, não da PNAD Contínua; a aplicação estima rendas em reais deflacionados do período, não em reais correntes.
2. Amostra aleatória simples de 200 mil registros, sem pesos amostrais e sem semente na extração.
3. Recorte do alvo em 1%–99% aplicado também ao teste: as métricas não valem para as caudas da distribuição.
4. Ano da pesquisa não usado como atributo: viés temporal de até ±0,15 em log.
5. Ocupação e ramo de atividade disponíveis só para 1992–2001 e tratados como numéricos.
6. Divisão não agrupada por domicílio (efeito medido nulo).
7. Ausência de identificador de pessoa: duplicação de indivíduos não verificável.
8. Variáveis não observadas (habilidade, qualidade da educação, rede de contatos) limitam o R² (≈ 0,59 em log).
9. Fatores de smearing inconsistentes entre modelos na versão do artigo.
10. Intervalos aproximados, não calibrados; σ estimado no teste.
11. Hiperparâmetros sem busca sistemática na versão final; o CatBoost residual atingiu o limite de 1.000 iterações.
12. Coeficientes do Mincer descrevem associações condicionais, não efeitos causais.

---

## 13. Reprodutibilidade

| Componente | Versão usada nesta auditoria (`.venv`) | `requirements.txt` (Docker) |
|---|---|---|
| Python | 3.10.12 | imagem `python:3.11-slim` |
| catboost | 1.2.8 | 1.2.8 |
| scikit-learn | 1.7.2 | 1.6.1 |
| pandas / numpy | 2.3.2 / 2.2.6 | 2.2.3 / 2.0.2 |
| scipy / matplotlib | 1.15.3 / 3.10.6 | — |
| fastapi / uvicorn / pydantic | 0.128.0 / 0.40.0 / 2.12.5 | 0.115.12 / 0.34.0 / — |

A versão do scikit-learn usada para serializar `mincer_hybrid_v1.pkl` não está registrada no artefato (**não confirmado**). Passos e comandos: `GUIA_REPRODUCAO.md`. Hashes: `resultados/hashes_artefatos.csv`.

---

## 14. Evidências

| Arquivo | Conteúdo |
|---|---|
| `resultados/auditoria_dados.json` | contagens, anos, validação do prefixo de id, independência, semântica das categorias |
| `resultados/metricas_reproduzidas.csv` | reprodução das métricas e diferenças em relação ao artigo |
| `resultados/comparacao_pareada_subconjunto.csv` | Mincer V1 × V5 × híbrido nos empregados; estágio estrutural no teste completo |
| `resultados/sensibilidade_smearing.csv`, `curva_r2_vs_fator_smearing.csv` | fatores e métricas |
| `resultados/baselines.csv` | baselines |
| `resultados/residuos_resumo.csv` | estatísticas de resíduos |
| `resultados/desempenho_por_faixa_renda*.csv` | quintis e decis |
| `resultados/desempenho_por_ano.csv` | métricas por ano |
| `resultados/importancia_variaveis.csv` | três métodos de importância |
| `resultados/coeficientes_lineares.csv` | coeficientes dos estágios lineares |
| `resultados/cobertura_intervalos.csv` | cobertura dos intervalos |
| `resultados/cv_folds.csv`, `cv_resumo.csv` | validação cruzada |
| `resultados/auditoria_inferencia*.{json,csv}` | API: perfis e códigos |
| `resultados/previsoes_teste.parquet` | previsões por registro do teste |
| `graficos/*.png` (300 dpi) e `*.svg` | 13 gráficos |
| `demonstracao/` | capturas e respostas reais da aplicação |
