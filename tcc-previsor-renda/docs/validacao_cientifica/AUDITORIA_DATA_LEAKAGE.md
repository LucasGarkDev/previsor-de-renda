# Auditoria de validade científica e vazamento de dados

**Projeto:** Previsão de renda mensal no Brasil com aprendizado de máquina — Mincer, CatBoost e modelo híbrido
**Data da auditoria:** 01/12/2026
**Escopo:** base V3 (`data/processed/v3/`), modelos finais (Mincer estrutural, CatBoost V5 Global, Híbrido V1), scripts de avaliação e validação cruzada, API de inferência.
**Método:** leitura do código, inspeção dos artefatos persistidos (`models/`, `artifacts/`) e recomputação com os artefatos originais. Nenhum modelo final foi retreinado ou substituído.

Scripts que produzem as evidências citadas (executar a partir de `tcc-previsor-renda/`):

| Script | Evidências produzidas |
|---|---|
| `python -m ml_pipeline.src.validacao.auditoria_dados` | `resultados/auditoria_dados.json`, `contagens_pipeline.csv`, `distribuicao_anos.csv`, `hashes_artefatos.csv` |
| `python -m ml_pipeline.src.validacao.avaliacao_complementar` | `resultados/metricas_reproduzidas.csv`, `sensibilidade_smearing.csv`, `sensibilidade_sobreposicao_domicilios.csv`, `cobertura_intervalos.csv` |
| `python -m ml_pipeline.src.validacao.validacao_cruzada_complementar` | `resultados/cv_folds.csv`, `cv_resumo.csv` |
| `python -m ml_pipeline.src.validacao.auditoria_inferencia` | `resultados/auditoria_inferencia.json`, `auditoria_inferencia_perfis.csv` |

Legenda de classificação: **Confirmada e adequada** · **Problema identificado** · **Evidência insuficiente** · **Não aplicável**.

---

## 1. Síntese

Nenhum vazamento capaz de invalidar as métricas finais no conjunto de teste foi encontrado. O conjunto de teste (25.801 registros, hash de conteúdo `9630ddbb831589d2dd50c586b7201ab5`) não participa de nenhuma etapa de ajuste dos modelos finais, e os três modelos foram avaliados sobre exatamente os mesmos registros. As métricas do artigo foram reproduzidas até a quarta casa decimal.

Foram identificados, porém, problemas metodológicos que **alteram a interpretação** dos resultados e que precisam constar no artigo:

| # | Problema | Gravidade | Efeito |
|---|---|---|---|
| P1 | A base é a **PNAD anual compatibilizada (1992–2014)**, não a PNAD Contínua | **Crítica (descrição dos dados)** | Título, resumo e metodologia descrevem a fonte de forma incorreta |
| P2 | Fatores de smearing inconsistentes entre modelos (CatBoost V5 = 1,0; Híbrido = 1,2539, calculado com resíduos do estágio Mincer) | **Crítica (interpretação)** | A superioridade do híbrido na escala original (R² 0,4906 vs 0,4635) desaparece quando os dois recebem a correção de Duan de forma consistente (0,4937 vs 0,4957) |
| P3 | Validação cruzada original usa `id_domicilio` como atributo, `KFold` sem agrupamento e hiperparâmetros diferentes dos modelos finais | Moderada | Os valores de CV reportados não correspondem exatamente aos modelos finais; o protocolo corrigido está na seção 2.7 |
| P4 | Domicílios compartilhados entre treino e teste (1.129 linhas do teste; 4,4%) | Baixa | Teste de sensibilidade mostra efeito nulo (R² log 0,5917 sem essas linhas vs 0,5913) |
| P5 | Desvio padrão do intervalo da API (σ = 0,5737) estimado nos resíduos do **teste** | Baixa | A cobertura medida no teste não é independente; σ na validação = 0,5697 (diferença desprezível) |
| P6 | Limites de recorte de outliers (quantis 1% e 99%) calculados na base inteira antes da divisão | Baixa | Define a população de estudo; não ajusta parâmetros de modelo |
| P7 | Escolha entre versões (V4/V5/V6) e do modelo implantado informada por métricas no teste | Baixa / evidência insuficiente | Leve otimismo possível na comparação entre versões; diferenças são da ordem de 0,001–0,003 em R² log |

---

## 2. Verificações de vazamento

### 2.1 Variável-alvo entre os atributos

| Verificação | Resultado | Evidência |
|---|---|---|
| Alvo `renda_mensal_ocupacao_principal_deflacionado` entre as entradas do CatBoost V5 | **Confirmada e adequada** — ausente. Os 16 atributos são: anos_estudo, ultimo_grau_frequentado, sabe_ler_escrever, idade, sexo, raca_cor, trabalhou_semana, ocupacao_semana, atividade_ramo_negocio_semana, posicao_ocupacao, possui_carteira_assinada, horas_trabalhadas_semana, sigla_uf, regiao, zona_urbana, regiao_metropolitana | `models/catboost_v5_global.joblib` → `model.feature_names_` |
| Alvo entre as entradas do CatBoost residual | **Confirmada e adequada** — ausente. 22 atributos = 16 acima + idade_quadrado, experiencia_aprox, idade_x_estudo, estudo_x_horas, estudo_x_carteira, idade_x_horas | `models/catboost_residual_v1.cbm` → `feature_names_`; `train_hybrid_v1.py` remove `[target, "id_domicilio"]` |
| Alvo no estágio linear (Mincer) | **Confirmada e adequada** — entradas: anos_estudo, experiencia_aprox, idade_quadrado, sexo, regiao, possui_carteira_assinada | `models/mincer_hybrid_v1.pkl` |
| `log_target` entre as entradas | **Confirmada e adequada** — a coluna não existe na base V3 (24 colunas inspecionadas); `train_catboost_v5_global.py` ainda a remove preventivamente | `resultados/inventario_colunas.csv` |
| Atributos derivados da renda | **Confirmada e adequada** — os 6 atributos derivados (V6/V7) usam apenas idade, anos de estudo, horas e carteira. Nenhuma outra variável de renda (todos os trabalhos, domiciliar, familiar) foi extraída | `features/feature_engineering_v6.py`, `_v7.py`; consulta SQL em `resultados/consulta_sql_extracao_v3.sql` |

### 2.2 Identificadores

| Verificação | Resultado | Evidência |
|---|---|---|
| `id_domicilio` nos modelos finais | **Confirmada e adequada** — removido em V5 e no híbrido | scripts de treino; `feature_names_` dos artefatos |
| `id_domicilio` na validação cruzada original | **Problema identificado (P3)** — `cross_validate_catboost.py` e `cross_validate_hybrid.py` fazem `df.drop(columns=[target])`, mantendo `id_domicilio`, que é `object` e entra como atributo categórico (codificado por estatísticas de alvo do CatBoost) | `ml_pipeline/src/models/cross_validate_*.py` |
| Histórico | O CatBoost V2 com `id_domicilio` atingiu R² = 0,9950, interpretado no relatório parcial como *proxy leakage* e corrigido a partir da V2 "no_id". A auditoria confirma que a correção foi mantida nos modelos finais | `docs/relatorio_parcial_projeto_diplomacao_1.md` |

### 2.3 Transformações e estatísticas calculadas antes da divisão

| Etapa | Momento | Classificação |
|---|---|---|
| Engenharia de atributos V6/V7 | Antes da divisão, mas **linha a linha** (sem estatísticas agregadas) | Confirmada e adequada |
| Recorte de outliers por quantis 1%/99% do alvo (R$ 56,00 e R$ 9.466,00) | Quantis calculados na base inteira (175.455 rendas válidas) antes da divisão | Problema identificado de baixo impacto (P6): define a população de estudo; aplica-se igualmente ao teste, que portanto também exclui as caudas |
| Faixas de estratificação (5 quantis do alvo) | Na base inteira | Confirmada e adequada (prática usual de estratificação; não ajusta modelos) |
| Imputação no CatBoost V5 | Constante −999 em numéricas; categóricas convertidas em texto | Confirmada e adequada (sem estatística dos dados) |
| Imputação no estágio Mincer do híbrido | `SimpleImputer` (mediana/moda) dentro do `Pipeline`, ajustado apenas no treino | Confirmada e adequada |
| Imputação na CV original | Mediana calculada no treino inteiro antes dos folds | Problema de baixo impacto (afeta apenas a CV; não toca o teste) |

### 2.4 Uso do conjunto de teste

| Verificação | Resultado |
|---|---|
| Early stopping e `use_best_model` | Usam o conjunto de **validação** (V5: 1.982 árvores de 2.000; residual: 1.000 de 1.000) — Confirmada e adequada |
| Seleção entre versões do CatBoost (V4, V5, V6) e decisão de implantar o híbrido | `evaluate_all_models.py` ranqueia todos os modelos no **teste**; os relatórios comparam versões com métricas de teste — **Evidência insuficiente / risco baixo (P7)**. As diferenças entre candidatos são pequenas (V6: R² log 0,5898 vs V5: 0,5913) |
| σ do intervalo da API | `prediction_interval_hybrid.py` calcula `np.std` dos resíduos do **teste** (0,5737) — Problema de baixo impacto (P5). Com a validação, σ = 0,5697 |
| Fator de smearing | Calculado nos resíduos de **treino** em todos os modelos — sem vazamento (ver P2 para a inconsistência de especificação) |

### 2.5 Independência entre os conjuntos (pessoa e domicílio)

- A tabela extraída não contém identificador de pessoa (`ordem` não foi selecionada). **Não é possível comprovar** que a mesma pessoa não aparece em mais de um conjunto — **Evidência insuficiente**. Contudo, a PNAD anual não acompanha pessoas entre anos e o `id_domicilio` inclui o ano no prefixo; registros idênticos em todos os atributos entre treino e teste são raros (24 de 25.801).
- **Domicílio:** a extração tem 192.840 domicílios distintos em 200.000 registros; 14.133 registros pertencem a domicílios com mais de um morador amostrado (moradores diferentes do mesmo domicílio no mesmo ano). A divisão foi estratificada por renda, **não agrupada por domicílio** (`GROUP_COLUMN = "id_domicilio"` está definido em `settings.py`, mas não é usado em `make_splits_v3.py`). Resultado: 1.121 domicílios em comum entre treino e teste, afetando 1.129 linhas do teste (4,4%) — **Problema identificado (P4)**.
- **Teste de sensibilidade** (`resultados/sensibilidade_sobreposicao_domicilios.csv`):

| Modelo | Teste completo (n = 25.801) | Sem domicílios do treino (n = 24.672) |
|---|---|---|
| CatBoost V5 — R² log / R² / RMSE | 0,5913 / 0,4635 / R$ 934,09 | 0,5917 / 0,4631 / R$ 937,45 |
| Híbrido V1 — R² log / R² / RMSE | 0,5889 / 0,4906 / R$ 910,17 | 0,5891 / 0,4899 / R$ 913,73 |

Conclusão: a sobreposição de domicílios **não infla** as métricas finais. Como os modelos finais não recebem `id_domicilio` nem variáveis específicas do domicílio além de `zona_urbana` e `regiao_metropolitana`, não há mecanismo de memorização domiciliar.

### 2.6 Independência do modelo híbrido

- O CatBoost residual é treinado com resíduos **dentro da amostra** do estágio linear (`residual_train = y_train_log − mincer.predict(X_train)`).
- O estágio linear tem 10 coeficientes e foi ajustado com 120.402 observações: R² log de 0,4398 no treino, 0,4420 na validação e 0,4415 no teste. Não há sobreajuste, portanto os resíduos dentro e fora da amostra têm a mesma distribuição. **Não caracteriza vazamento.**
- Os resíduos de validação usados no early stopping foram calculados com o estágio linear ajustado só no treino; o teste não participa do treinamento de nenhum estágio. Classificação: **Confirmada e adequada**.

### 2.7 Validação cruzada

| Verificação | Resultado |
|---|---|
| Reprodução dos valores reportados | **Confirmada**: a replicação fiel dos scripts originais (protocolo A) reproduz 0,5816 ± 0,0047 (CatBoost) e 0,5807 ± 0,0051 (híbrido) |
| Partições | **Problema identificado (P3)**: `KFold` sem agrupamento, com `id_domicilio` como atributo e hiperparâmetros diferentes do V5 final |
| Efeito do problema | **Nulo** sobre o desempenho fora da amostra: com `GroupKFold` por domicílio, sem `id_domicilio` e com a especificação final (protocolo B), CatBoost V5 = 0,5826 ± 0,0043 e híbrido = 0,5805 ± 0,0047. O identificador só reduziu os resíduos dentro da amostra (fator de Duan do híbrido 1,120 no protocolo A vs 1,171 no B) |
| Escala original | Com Duan por fold: CatBoost V5 0,4790 ± 0,0098; híbrido 0,4771 ± 0,0097 (protocolo B) |
| Estabilidade da ordenação | CatBoost V5 > híbrido nos 5 folds (diferença média 0,0021 em R² log) |

Evidência: `resultados/cv_folds.csv`, `resultados/cv_resumo.csv`, `graficos/08_validacao_cruzada.png`.

---

## 3. Consistência matemática das métricas (P2 e linha "Mincer")

### 3.1 Reprodução

Os valores do artigo foram recomputados com os artefatos persistidos (`resultados/metricas_reproduzidas.csv`, `comparacao_pareada_subconjunto.csv`):

| Modelo (artigo) | Artefato que reproduz o valor | n | R² log | R² | RMSE (R$) | MAE (R$) | Status |
|---|---|---:|---:|---:|---:|---:|---|
| Mincer | **estágio linear do híbrido** (`mincer_hybrid_v1.pkl`) com smearing 1,2539 | 25.801 | 0,4415 | 0,3513 | 1.027,06 | 592,63 | Reproduzido (diferença < 10⁻⁴) |
| CatBoost V5 | `catboost_v5_global.joblib`, smearing 1,0 | 25.801 | 0,5913 | 0,4635 | 934,09 | 482,82 | Reproduzido |
| Híbrido | Mincer + residual, smearing 1,2539 | 25.801 | 0,5889 | 0,4906 | 910,17 | 528,32 | Reproduzido |

- A linha "Mincer" do artigo **não** corresponde ao artefato `artifacts/mincer_v1/` (OLS clássico com experiência e experiência²). Esse artefato, avaliado por `evaluate_mincer_v1.py`, elimina 9.382 linhas do teste por `dropna` em `possui_carteira_assinada` (nula para conta própria e empregadores) e produz R² log 0,4763, R² 0,3637, RMSE R$ 806,15 e MAE R$ 449,71 em **16.419 empregados** — população diferente. O artigo deve descrever o Mincer reportado como o **estágio estrutural estendido do híbrido**.
- Todos os modelos usam o mesmo alvo, a mesma escala monetária (R$ deflacionados) e os mesmos registros.
- Identidade RMSE² = (1 − R²)·Var(y) verificada para todos os modelos (erro relativo < 10⁻¹⁶), com Var(y) populacional do teste.
- Pequena inconsistência: o CatBoost V5 foi treinado com `log1p(y)`, mas avaliado como se a saída fosse `log(y)` (inversa `exp` em vez de `expm1`). Efeito: R² original 0,4635 (exp) vs 0,4632 (expm1) — desprezível.

### 3.2 Smearing inconsistente (P2) — achado principal para a interpretação

| Configuração | Fator | R² original | RMSE (R$) | MAE (R$) |
|---|---:|---:|---:|---:|
| CatBoost V5 como no artigo (sem correção) | 1,0000 | 0,4635 | 934,09 | 482,82 |
| CatBoost V5 com Duan (resíduos de treino) | 1,1688 | **0,4957** | **905,55** | 504,39 |
| CatBoost V5 com Duan (resíduos de validação) | 1,1786 | 0,4960 | 905,28 | 506,75 |
| Híbrido como no artigo (resíduos do estágio Mincer) | 1,2539 | 0,4906 | 910,17 | 528,32 |
| Híbrido com Duan (resíduos finais de treino) | 1,1739 | 0,4937 | 907,37 | 506,08 |
| Híbrido com Duan (resíduos finais de validação) | 1,1847 | 0,4940 | 907,15 | 508,68 |
| Híbrido sem correção | 1,0000 | 0,4610 | 936,25 | 483,92 |

- `train_catboost_v5_global.py` só calcula smearing se `ENABLE_SMEARING = True`; em `settings.py` está `False`, e o artefato guarda `smearing_factor = 1.0`. Os relatórios V5 afirmam "smearing aplicado", o que **não se confirma** no artefato final.
- `train_hybrid_v1.py` calcula `np.mean(np.exp(residual_train))` com `residual_train = y − Mincer`, ou seja, os resíduos do **primeiro estágio**, cuja variância é maior que a do modelo combinado. O fator correto de Duan para o híbrido é 1,1739.
- Com tratamento consistente, CatBoost V5 e Híbrido ficam praticamente empatados, com leve vantagem do CatBoost em R², RMSE e MAE. A afirmação "o híbrido apresenta melhor R² e menor RMSE na escala original" **não se sustenta como propriedade do modelo**; ela decorre do fator de retransformação.
- As métricas em log (0,5913 vs 0,5889) **não são afetadas** por esse problema.
- **Recomendação:** manter os valores originais no artigo e acrescentar a tabela de sensibilidade, ou adotar Duan consistente para ambos e reescrever a conclusão comparativa. Não houve alteração dos artefatos.

---

## 4. Validade externa e escopo

- **Fonte (P1):** a consulta usa `basedosdados.br_ibge_pnad.microdados_compatibilizados_*`, que é a PNAD **anual** (não a PNAD Contínua, `br_ibge_pnadc`). O ano, embora não extraído como coluna, foi recuperado do prefixo de `id_domicilio` e validado (concordância de 100% entre o código de UF do prefixo e `sigla_uf`, considerando TO agregado a GO). Anos presentes: 1992, 1993, 1995, 1997–1999, 2001–2009 e 2011–2014 (19 edições). Os registros de 2015 têm alvo 100% nulo e foram eliminados.
- **Período monetário:** a documentação do esquema da tabela de domicílios descreve o deflator como "base outubro de 2012"; a tabela de pessoas não explicita a base. Status: parcialmente confirmado.
- **Amostragem:** `ORDER BY RAND() LIMIT 200000`, sem semente e sem pesos amostrais (`peso_amostral` não foi usado). Os resultados descrevem desempenho preditivo na amostra, não estimativas populacionais.
- **Ano ausente dos atributos:** o resíduo médio em log varia de −0,155 (2003) a +0,150 (2014): o modelo subestima rendas recentes e superestima as de 2003–2005 (`resultados/desempenho_por_ano.csv`). Um modelo linear só com dummies de ano explica R² log = 0,024; acrescentar o ano ao Mincer estrutural eleva R² log de 0,4415 para 0,4493 (análise exploratória, não substitui os modelos).

---

## 5. Correspondência treino × inferência na API (não afeta as métricas)

A auditoria encontrou divergências de codificação entre a base de treino e o `feature_builder` da API. Elas **não alteram as métricas científicas** (calculadas diretamente sobre o teste), mas alteravam as previsões exibidas pela aplicação:

| Variável | Código na base de treino (evidência) | API original | Correção aplicada |
|---|---|---|---|
| raca_cor | 8 = parda (42,9%), 6 = amarela (0,4%), 0 = indígena (0,3%) | parda→6, amarela→8, indígena→8 | parda→8, amarela→6, indígena→0 |
| posicao_ocupacao | 1 = empregado (71,5%; único com carteira definida), 2 = conta própria, 3 = empregador (renda mediana R$ 2.089) | empregado→3, empregador→1 | empregado→1, empregador→3 |
| ultimo_grau_frequentado | "último curso frequentado": 4 fundamental regular (mediana de 5 anos de estudo), 5 médio regular (11), 6 superior (15) | médio completo→4, superior incompleto→5 etc. | fundamental→4, médio→5, superior→6 |
| possui_carteira_assinada | nula para conta própria e empregador | sempre 0/1 | nula para essas posições |
| sigla_uf = TO | inexistente na base (TO agregado a GO, região 5) | TO, região 1 | GO, região 5 |

Efeito no perfil padrão do formulário: R$ 2.612,78 → R$ 1.381,03 (−47,1%). Detalhes em `resultados/auditoria_inferencia_perfis.csv`. A correção está em commit separado, com testes automatizados.

Pendentes (documentados, sem alteração): `ocupacao_semana` e `atividade_ramo_negocio_semana` só existem na base para 1992–2001 (68,4% nulos) e a API trata `ocupacao_semana` como booleano; o efeito de enviá-las como nulas é de −3,7% a +1,5% nos perfis testados. Os 11 campos de domicílio do formulário não são usados por nenhum modelo.

---

## 6. Recomendações

1. Corrigir a descrição da fonte de dados (PNAD anual compatibilizada, 1992–2014) em título, resumo, metodologia e slides.
2. Apresentar a tabela de sensibilidade ao smearing e reformular a conclusão sobre a escala original.
3. Descrever o "Mincer" reportado como estágio estrutural estendido do híbrido (com idade² em vez de experiência²).
4. Complementar os resultados de CV com os do protocolo corrigido (GroupKFold por domicílio, especificação idêntica à final): CatBoost V5 0,5826 ± 0,0043; híbrido 0,5805 ± 0,0047.
5. Declarar explicitamente: amostra não ponderada, recorte 1%–99%, ausência do ano como atributo, valores em R$ deflacionados (base do deflator documentada como outubro/2012).
6. Para trabalhos futuros: divisão agrupada por domicílio desde a origem, extração com semente e coluna `ano`, uso de pesos amostrais e intervalos calibrados em validação (quantis empíricos atingem 95,0% de cobertura no teste).
