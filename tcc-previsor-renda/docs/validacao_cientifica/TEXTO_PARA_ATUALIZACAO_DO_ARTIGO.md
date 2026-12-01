# Texto para atualização do artigo

Textos em linguagem científica formal, prontos para incorporação. Todos os números provêm de `RELATORIO_CIENTIFICO_FINAL.md` e dos arquivos em `resultados/`. As figuras citadas estão em `graficos/` (PNG 300 dpi e SVG).

**Correção obrigatória em todo o artigo e nos slides:** substituir "PNAD Contínua" por "PNAD anual (microdados compatibilizados, 1992–2014)". O título do artigo pode ser mantido.

---

## 3.1 Base de dados e definição do problema

Os dados utilizados provêm da Pesquisa Nacional por Amostra de Domicílios (PNAD) anual do Instituto Brasileiro de Geografia e Estatística (IBGE), na versão de microdados compatibilizados disponibilizada pela plataforma Base dos Dados no Google BigQuery. Foram combinadas as tabelas `microdados_compatibilizados_pessoa` e `microdados_compatibilizados_domicilio` do conjunto `br_ibge_pnad`, por meio de junção à esquerda pelo identificador do domicílio, executada no próprio BigQuery. A consulta selecionou pessoas com 18 anos ou mais que trabalharam na semana de referência e extraiu uma amostra aleatória simples de 200.000 registros.

A consulta não incluiu a coluna de ano. O ano de cada registro foi recuperado posteriormente a partir do prefixo do identificador do domicílio, que codifica o ano e a unidade da federação; a concordância entre a UF codificada no identificador e a UF declarada foi de 100%, considerando a agregação de Tocantins a Goiás adotada pela base compatibilizada. A amostra abrange 19 edições da pesquisa: 1992, 1993, 1995, 1997 a 1999, 2001 a 2009 e 2011 a 2014. Os anos de 1994, 2000 e 2010 não possuem PNAD anual, e os registros de 2015 foram descartados por não apresentarem o rendimento deflacionado.

A variável-alvo é `renda_mensal_ocupacao_principal_deflacionado`, o rendimento mensal da ocupação principal em valores deflacionados pela própria base (a documentação do esquema indica deflator com base em outubro de 2012). O problema é formulado como regressão supervisionada: estimar essa renda a partir de características educacionais, demográficas, ocupacionais e geográficas do indivíduo. Os resultados referem-se ao desempenho preditivo na amostra e não constituem estimativas populacionais, uma vez que os pesos amostrais não foram utilizados.

## 3.2 Preparação dos dados e engenharia de atributos

Dos 200.000 registros extraídos, 175.455 possuíam rendimento válido. Para reduzir a influência de valores extremos, foram mantidas apenas as observações entre os percentis 1 e 99 da renda (R$ 56,00 e R$ 9.466,00), resultando em 172.003 registros. Os quantis foram calculados sobre a base consolidada, de modo que a população de estudo, inclusive o conjunto de teste, exclui as caudas da distribuição.

Foram utilizados 16 atributos originais: anos de estudo, último curso frequentado, alfabetização, idade, sexo, cor ou raça, indicador de trabalho na semana, códigos de ocupação e de ramo de atividade, posição na ocupação, carteira de trabalho assinada, horas trabalhadas por semana, UF, grande região, situação urbana e região metropolitana. Os códigos de ocupação e de ramo de atividade estão preenchidos apenas para as edições de 1992 a 2001 (68,4% de ausência), e o indicador de trabalho na semana é constante em razão do filtro aplicado. O identificador do domicílio foi excluído dos atributos preditivos, após uma versão preliminar que o utilizava ter alcançado R² de 0,995, resultado interpretado como vazamento indireto por memorização domiciliar.

A engenharia de atributos, aplicada linha a linha, gerou seis variáveis derivadas: idade ao quadrado; experiência potencial aproximada, definida como max(0, idade − anos de estudo − 6); e as interações idade × anos de estudo, anos de estudo × horas, anos de estudo × carteira assinada e idade × horas. Os valores ausentes foram tratados de forma específica a cada modelo: no CatBoost, valores numéricos ausentes receberam o valor sentinela −999 e as categorias ausentes foram mantidas como categoria própria; no componente linear, utilizou-se imputação pela mediana e pela moda ajustada exclusivamente no conjunto de treino, mantendo-se a ausência de carteira assinada (característica de trabalhadores por conta própria e empregadores) como categoria explícita.

## 3.3 Transformação da renda e modelos avaliados

Em razão da forte assimetria à direita da renda (média de R$ 1.113,57 e mediana de R$ 705,00 no treino; Figura 9), os modelos foram ajustados sobre o logaritmo da renda. A retransformação para a escala monetária utiliza o estimador de *smearing* de Duan (1983), ŷ = exp(ŷ_log)·s, em que s é a média de exp(ε̂) sobre os resíduos de treino.

Foram avaliadas três abordagens:

1. **Modelo estrutural de Mincer estendido.** Regressão linear por mínimos quadrados ordinários, sem regularização: ln y = β₀ + β₁·estudo + β₂·experiência + β₃·idade² + γ·homem + Σδᵣ·regiãoᵣ + θ₁·carteira + θ₂·carteira ausente + ε. A especificação difere da equação clássica de Mincer (1974), ln w = β₀ + β₁S + β₂X + β₃X² + ε, por utilizar a idade ao quadrado no lugar do quadrado da experiência e por incluir controles de sexo, região e formalização. O retorno estimado de um ano adicional de estudo, mantida a idade constante, é β₁ − β₂ ≈ 0,102 log-pontos (≈ 10,7%).
2. **CatBoost V5 Global.** Gradient boosting com árvores simétricas e tratamento nativo de variáveis categóricas, treinado sobre log(1 + renda) com os 16 atributos originais (10 categóricos): profundidade 8, taxa de aprendizado 0,03, perda RMSE, semente 42, regularização L2 = 3, limite de 2.000 iterações e parada antecipada após 100 iterações sem melhora na validação. O modelo final contém 1.982 árvores.
3. **Modelo híbrido (Mincer + CatBoost residual).** O componente linear acima é ajustado primeiro; em seguida, um CatBoost (profundidade 8, taxa de aprendizado 0,05, até 1.000 iterações, parada antecipada na validação; 22 atributos, incluindo os derivados) é treinado sobre os resíduos em log. A previsão final é ŷ_log = ŷ_Mincer + ε̂_CatBoost. O modelo residual atingiu o limite de 1.000 árvores. Como o componente linear possui apenas 10 coeficientes estimados com 120.402 observações (R² log de 0,440 no treino e 0,442 no teste), os resíduos dentro da amostra usados no segundo estágio não diferem sistematicamente dos resíduos fora da amostra.

## 3.4 Divisão dos dados e controle de vazamento

A base foi dividida em treino (70%; 120.402 registros), validação (15%; 25.800) e teste (15%; 25.801), por amostragem estratificada em cinco quantis de renda e semente fixa (42). A integridade do conjunto de teste é verificável pelo hash de conteúdo `9630ddbb831589d2dd50c586b7201ab5`. O conjunto de validação foi usado exclusivamente para a parada antecipada, e o conjunto de teste foi reservado para a avaliação final.

Uma auditoria específica verificou que nem a variável-alvo, nem transformações dela, nem outras variáveis de renda, nem o identificador do domicílio integram os atributos dos modelos finais, e que a imputação do componente linear foi ajustada apenas no treino. A divisão não foi agrupada por domicílio: 4,4% das linhas do teste pertencem a domicílios com outro morador no treino. Um teste de sensibilidade, removendo essas linhas, produziu R² log de 0,5917 para o CatBoost V5 (0,5913 no teste completo) e 0,5891 para o híbrido (0,5889), indicando que a sobreposição não infla as métricas. A base não contém identificador individual, de modo que a eventual repetição de uma mesma pessoa não pode ser verificada diretamente; contudo, a PNAD anual não acompanha indivíduos entre edições e apenas 24 registros do teste são idênticos a registros do treino em todos os atributos.

## 3.5 Protocolo experimental e métricas

Os modelos foram comparados no mesmo conjunto de teste pelo coeficiente de determinação (R²), pela raiz do erro quadrático médio (RMSE) e pelo erro absoluto médio (MAE), tanto na escala logarítmica quanto na escala monetária, após retransformação. Como referência mínima, foram avaliadas previsões constantes iguais à média (R$ 1.113,57) e à mediana (R$ 705,00) da renda de treino. Complementarmente, foram analisados os resíduos (média, dispersão, assimetria, teste de Breusch-Pagan na versão de Koenker e teste de Jarque-Bera), o desempenho por quintil e decil da renda observada, o desempenho por ano da pesquisa e a sensibilidade das métricas monetárias ao fator de *smearing*.

A estabilidade dos resultados foi avaliada por validação cruzada em cinco partições sobre o conjunto de treino. Foram executados dois protocolos: a replicação do procedimento original (partição aleatória simples, com configuração de 1.000 iterações e taxa de aprendizado 0,05 para ambos os CatBoost) e um protocolo corrigido, com partições agrupadas por domicílio (`GroupKFold`), de modo que nenhum domicílio aparece simultaneamente em treino e validação, e com a especificação exata dos modelos finais. No protocolo corrigido, os fatores de *smearing* foram estimados apenas na parte de treino de cada partição, e as métricas foram calculadas nas escalas logarítmica e monetária.

## 3.6 Explicabilidade, incerteza e uso responsável

A explicabilidade combina os coeficientes do componente linear, interpretáveis como semielasticidades condicionais, e as importâncias do CatBoost, calculadas por três métodos (*PredictionValuesChange*, *LossFunctionChange* na validação e média do valor absoluto de SHAP em 5.000 registros de validação). As importâncias indicam contribuição preditiva e não devem ser interpretadas como efeitos causais.

A aplicação apresenta, além da estimativa pontual, um intervalo aproximado obtido na escala logarítmica, [exp(ŷ_log ± 1,96σ)]·s, com σ = 0,5737. Trata-se de uma aproximação log-normal baseada em resíduos, e não de um intervalo preditivo calibrado: σ foi estimado nos resíduos do conjunto de teste e a multiplicação dos limites pelo fator de *smearing*, que corrige a média e não os quantis, desloca o intervalo para cima. Sua cobertura empírica no teste é de 93,1% (5,4% das rendas abaixo do limite inferior e 1,5% acima do superior). Um intervalo construído com os quantis empíricos de 2,5% e 97,5% dos resíduos de validação atinge 95,0% de cobertura no teste, com 2,5% em cada cauda.

Quanto ao uso responsável, as estimativas referem-se a reais deflacionados pela base, sob as condições médias de 1992 a 2014, e não a valores correntes; incorporam associações entre renda e atributos como sexo e cor ou raça, que refletem desigualdades estruturais do mercado de trabalho e não devem fundamentar decisões sobre indivíduos (crédito, contratação ou elegibilidade a benefícios). A aplicação tem finalidade acadêmica e exploratória.

## 3.7 Arquitetura e implementação

O sistema é composto por um pipeline em Python (extração no BigQuery, transformação, engenharia de atributos, divisão, treinamento e avaliação), uma API em FastAPI e uma interface em React com Vite, orquestrados por Docker Compose (nginx encaminha as requisições do frontend ao backend). A API carrega o modelo híbrido e expõe os endpoints `POST /predict` e `GET /health`; as entradas são validadas pelo Pydantic (faixas numéricas e categorias permitidas), convertidas para a codificação da base de treino e submetidas aos dois estágios do modelo, retornando a renda estimada, o intervalo aproximado, o erro médio do modelo e uma observação interpretativa. A auditoria da correspondência entre treino e inferência identificou divergências na codificação de cor ou raça, posição na ocupação e último curso frequentado, que foram corrigidas e cobertas por 14 testes automatizados, todos aprovados.

## 3.8 Reprodutibilidade e execução

O código, os scripts de auditoria, os resultados tabulares, as figuras e as evidências da aplicação estão versionados no repositório do projeto. Os arquivos de dados processados e o artefato do CatBoost V5 não são versionados em razão do tamanho, mas são identificados por hashes SHA-256, e as métricas do artigo foram reproduzidas a partir deles até a quarta casa decimal. A extração original utilizou amostragem aleatória sem semente no BigQuery; portanto, a reprodução exata depende dos arquivos persistidos, e não de uma nova extração. As versões das bibliotecas (Python 3.10.12, CatBoost 1.2.8, scikit-learn 1.7.2, pandas 2.3.2) e os comandos estão documentados no guia de reprodução.

---

## 4. Resultados e discussão

A Tabela 1 apresenta o desempenho dos modelos no conjunto de teste (n = 25.801), conforme o protocolo original.

**Tabela 1 – Desempenho no conjunto de teste**

| Modelo | R² log | R² original | RMSE (R$) | MAE (R$) | Fator de *smearing* |
|---|---:|---:|---:|---:|---:|
| Média do treino (baseline) | −0,2058 | −0,0001 | 1.275,28 | 802,16 | — |
| Mediana do treino (baseline) | −0,0033 | −0,1086 | 1.342,68 | 703,57 | — |
| Mincer estendido | 0,4415 | 0,3513 | 1.027,06 | 592,63 | 1,2539 |
| CatBoost V5 | **0,5913** | 0,4635 | 934,09 | **482,82** | 1,0000 |
| Híbrido | 0,5889 | **0,4906** | **910,17** | 528,32 | 1,2539 |

Todos os modelos superam amplamente as previsões constantes (Figura 10): em relação à média do treino, o CatBoost V5 reduz o RMSE em 26,8% e o MAE em 39,8%. Na escala logarítmica, os modelos baseados em boosting explicam cerca de 59% da variância, ante 44% do modelo estrutural, o que indica que interações e não linearidades entre escolaridade, idade, jornada, posição na ocupação e localização acrescentam aproximadamente 15 pontos percentuais de variância explicada (Figuras 1 e 3).

As métricas na escala monetária, contudo, dependem do fator de retransformação. No protocolo original, o CatBoost V5 foi retransformado sem correção (fator 1,0), enquanto o híbrido utilizou 1,2539, valor calculado com os resíduos do componente linear. Quando a correção de Duan é aplicada de forma consistente, com os resíduos finais de treino de cada modelo, o CatBoost V5 atinge R² de 0,4957, RMSE de R$ 905,55 e MAE de R$ 504,39, e o híbrido, 0,4937, R$ 907,37 e R$ 506,08 (Tabela 2; Figura 11). Assim, a superioridade do híbrido na escala original observada na Tabela 1 decorre do fator de retransformação, e não da arquitetura do modelo; sob tratamento equivalente, os dois modelos têm desempenho praticamente indistinguível, com ligeira vantagem do CatBoost V5.

**Tabela 2 – Sensibilidade ao fator de *smearing* (teste)**

| Modelo | Fator | R² original | RMSE (R$) | MAE (R$) |
|---|---:|---:|---:|---:|
| CatBoost V5 — sem correção | 1,0000 | 0,4635 | 934,09 | 482,82 |
| CatBoost V5 — Duan (treino) | 1,1688 | 0,4957 | 905,55 | 504,39 |
| Híbrido — fator original | 1,2539 | 0,4906 | 910,17 | 528,32 |
| Híbrido — Duan (resíduos finais de treino) | 1,1739 | 0,4937 | 907,37 | 506,08 |

O fator de retransformação também explica o equilíbrio entre RMSE e MAE. Fatores maiores elevam todas as previsões, reduzem o erro nas rendas altas, que dominam o erro quadrático, e aumentam o erro nas rendas baixas, que dominam a contagem de observações: com o fator 1,2539, o híbrido superestima 68,7% das rendas do teste, contra 51,8% do CatBoost V5 sem correção.

A análise por faixa de renda (Figura 6) mostra que ambos os modelos comprimem a distribuição prevista em direção à média: no quintil inferior (R$ 56 a R$ 380), a renda média observada é de R$ 243 e a prevista pelo CatBoost V5, de R$ 403; no quintil superior (R$ 1.488 a R$ 9.466), a média observada é de R$ 3.076 e a prevista, de R$ 1.842. O erro absoluto concentra-se nas rendas mais altas (MAE de R$ 1.421 no quintil superior, ante R$ 180 a R$ 367 nos demais), o que é consistente com a heterocedasticidade observada na escala monetária (teste de Breusch-Pagan com p < 0,001) e ausente na escala logarítmica (p = 0,10 para o CatBoost V5 e p = 0,14 para o híbrido) (Figuras 4 e 5). Os resíduos em log são aproximadamente simétricos (assimetria de 0,08), mas apresentam caudas mais pesadas que a distribuição normal (curtose em excesso de 1,25).

Quanto à importância das variáveis (Figura 7), os anos de estudo respondem por 26,4% da importância do CatBoost V5, seguidos por horas trabalhadas (10,6%), idade (9,4%), sexo (8,3%) e região (7,7%), em consonância com a teoria do capital humano. No CatBoost residual do híbrido, após o componente linear absorver escolaridade, experiência, sexo, região e formalização, a importância desloca-se para horas trabalhadas (14,6%), posição na ocupação (12,7%), ocupação (8,0%), UF (7,5%) e ramo de atividade (7,2%), isto é, para dimensões ausentes da especificação de Mincer. No componente linear, cada ano de estudo associa-se a aproximadamente 10,7% de renda adicional, mantida a idade constante, e o coeficiente de sexo indica renda 56% maior para homens, *ceteris paribus* (exp(0,4456) − 1).

O desempenho varia ao longo do tempo (Figura 12). Como o ano não integra os atributos, os modelos estimam uma relação média do período 1992–2014: o resíduo médio em log é de −0,155 em 2003 (superestimação) e de +0,150 em 2014 (subestimação), e o R² log cai de 0,58–0,68 nas edições de 1992 a 2002 para 0,47–0,52 nas de 2012 a 2014. Em uma análise exploratória, a inclusão de indicadores de ano no modelo estrutural elevou o R² log de 0,4415 para 0,4493.

A validação cruzada confirma a estabilidade dos resultados (Figura 8). A replicação do protocolo original reproduziu os valores previamente obtidos (R² log de 0,5816 ± 0,0047 para o CatBoost e 0,5807 ± 0,0051 para o híbrido). No protocolo corrigido, com partições agrupadas por domicílio e a especificação exata dos modelos finais, obteve-se R² log de 0,5826 ± 0,0043 para o CatBoost V5, 0,5805 ± 0,0047 para o híbrido e 0,4395 ± 0,0063 para o modelo estrutural. O CatBoost V5 superou o híbrido em todas as cinco partições, por margem pequena (0,0012 a 0,0027). Com *smearing* de Duan estimado em cada partição, os R² na escala monetária foram de 0,4790 ± 0,0098 (CatBoost V5) e 0,4771 ± 0,0097 (híbrido), com RMSE de R$ 893,82 e R$ 895,40, respectivamente. O agrupamento por domicílio não reduziu o desempenho, o que reforça a ausência de vazamento domiciliar.

Em síntese, o aprendizado de máquina supera o modelo estrutural de forma substancial na escala logarítmica (+0,15 de R²), e a abordagem híbrida atinge desempenho equivalente ao CatBoost puro, preservando um componente linear interpretável. A escolha do híbrido para a aplicação justifica-se, portanto, pela interpretabilidade e não por ganho preditivo.

---

## 5. Conclusão e perspectivas

Este trabalho comparou um modelo estrutural inspirado na equação de Mincer, um modelo CatBoost e um modelo híbrido na previsão da renda mensal do trabalho principal, com microdados compatibilizados da PNAD anual de 1992 a 2014. Os modelos de boosting explicaram cerca de 59% da variância do logaritmo da renda no conjunto de teste, ante 44% do modelo estrutural, e todos superaram amplamente previsões ingênuas. O modelo híbrido obteve desempenho equivalente ao CatBoost puro quando ambos são retransformados de modo consistente, oferecendo a vantagem de decompor a previsão em um componente econômico interpretável e um componente não linear residual. A auditoria do protocolo não identificou vazamento de dados capaz de comprometer as métricas, e as métricas reportadas foram reproduzidas integralmente a partir dos artefatos persistidos.

As principais limitações são o uso de dados de 1992 a 2014 sem o ano como atributo, a ausência de pesos amostrais, a exclusão das caudas da distribuição, a disponibilidade restrita das variáveis de ocupação e ramo de atividade, a divisão não agrupada por domicílio e a natureza aproximada dos intervalos de incerteza. Como perspectivas, recomenda-se: (i) replicar o estudo com a PNAD Contínua recente, incorporando o período de referência como atributo; (ii) utilizar pesos amostrais e divisão agrupada por domicílio; (iii) padronizar a correção de *smearing* entre os modelos; (iv) calibrar intervalos preditivos com resíduos de validação ou regressão quantílica; (v) realizar busca sistemática de hiperparâmetros; e (vi) investigar a equidade das previsões entre grupos de sexo e cor ou raça.

---

## Referências sugeridas

- DUAN, N. Smearing estimate: a nonparametric retransformation method. *Journal of the American Statistical Association*, v. 78, n. 383, p. 605–610, 1983.
- MINCER, J. *Schooling, experience, and earnings*. New York: NBER, 1974.
- PROKHORENKOVA, L. et al. CatBoost: unbiased boosting with categorical features. In: *Advances in Neural Information Processing Systems 31*, 2018.
- KOENKER, R. A note on studentizing a test for heteroscedasticity. *Journal of Econometrics*, v. 17, n. 1, p. 107–112, 1981.

---

## Tabela adicional sugerida – Validação cruzada (5 partições agrupadas por domicílio, treino V3)

| Modelo | R² log | R² original (Duan) | RMSE (R$) | MAE (R$) |
|---|---|---|---|---|
| Mincer estendido | 0,4395 ± 0,0063 | 0,3493 ± 0,0070 | 998,94 ± 5,72 | 584,28 ± 2,99 |
| CatBoost V5 | 0,5826 ± 0,0043 | 0,4790 ± 0,0098 | 893,82 ± 5,30 | 499,75 ± 2,76 |
| Híbrido | 0,5805 ± 0,0047 | 0,4771 ± 0,0097 | 895,40 ± 5,09 | 501,30 ± 2,92 |

Valores: média ± desvio padrão populacional entre as partições. Replicação do protocolo original: CatBoost 0,5816 ± 0,0047 e híbrido 0,5807 ± 0,0051 (R² log).

## Correspondência das figuras

| Figura no texto | Arquivo |
|---|---|
| Figura 1 | `graficos/01_r2_modelos.png` |
| Figura 2 | `graficos/02_rmse_mae_modelos.png` |
| Figura 3 | `graficos/03_observado_vs_previsto.png` |
| Figura 4 | `graficos/04_distribuicao_residuos.png` |
| Figura 5 | `graficos/05_residuos_vs_previstos.png` |
| Figura 6 | `graficos/06_erros_por_faixa_renda.png` |
| Figura 7 | `graficos/07_importancia_variaveis.png` |
| Figura 8 | `graficos/08_validacao_cruzada.png` |
| Figura 9 | `graficos/09_distribuicao_renda.png` |
| Figura 10 | `graficos/10_comparacao_baselines.png` |
| Figura 11 | `graficos/11_sensibilidade_smearing.png` |
| Figura 12 | `graficos/12_residuo_medio_por_ano.png` |
| Figura 13 | `graficos/13_cobertura_intervalos.png` |
