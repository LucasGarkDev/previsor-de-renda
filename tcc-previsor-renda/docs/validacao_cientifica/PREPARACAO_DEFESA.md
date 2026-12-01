# Preparação para a defesa

Material de apoio para a apresentação à banca. Todos os números estão em `RELATORIO_CIENTIFICO_FINAL.md`.

## 1. Principais contribuições

1. **Comparação controlada** entre um modelo estrutural (Mincer estendido), um modelo de boosting (CatBoost V5) e um híbrido (Mincer + CatBoost residual) no mesmo conjunto de teste de 25.801 pessoas.
2. **Quantificação do ganho do aprendizado de máquina sobre a estrutura econômica:** +0,15 de R² na escala log (0,44 → 0,59).
3. **Modelo híbrido interpretável** com desempenho equivalente ao CatBoost puro: a previsão é decomposta em um componente econômico (retorno da escolaridade ≈ 10,7% ao ano, com idade fixa) e um componente não linear residual.
4. **Pipeline reprodutível e auditado:** métricas reproduzidas até a 4ª casa decimal a partir dos artefatos; auditoria de vazamento documentada; hashes dos dados e modelos.
5. **Sistema funcional:** API FastAPI + interface React + Docker, com 14 testes automatizados.

## 2. Justificativa das decisões metodológicas

| Decisão | Justificativa |
|---|---|
| Alvo em log | Renda muito assimétrica (média R$ 1.114 vs mediana R$ 705); na escala log, os resíduos não apresentam heterocedasticidade significativa (Breusch-Pagan p ≈ 0,10), enquanto na escala monetária ela é forte (p < 0,001) |
| Smearing de Duan | exp(E[log y]) estima a mediana condicional, não a média; o fator corrige a média na escala original |
| Recorte 1%–99% | Remove valores extremos (abaixo de R$ 56 e acima de R$ 9.466), que dominariam o RMSE; o custo é não avaliar as caudas |
| Estratificação por 5 quantis de renda | Mantém a distribuição do alvo semelhante nos três conjuntos |
| Validação separada do teste | Parada antecipada na validação; teste usado só na avaliação final |
| CatBoost | Tratamento nativo de categóricas de alta cardinalidade (UF, ocupação), estatísticas de alvo ordenadas (reduzem sobreajuste), bom desempenho em dados tabulares |
| Remoção de `id_domicilio` | Na V2, com o identificador, o R² chegou a 0,995 — sinal de memorização; removido desde então |
| Híbrido | Separa o componente teórico (capital humano) do componente não linear, preservando interpretabilidade |

## 3. Por que o CatBoost V5 (e por que a API usa o híbrido)

- **V5 é a melhor versão global do CatBoost:** R² log 0,5913 no teste. A V6, com as 6 interações adicionais, obteve 0,5898, ou seja, as interações explícitas não ajudam porque as árvores já capturam não linearidades. Segmentações (urbano, ES) não melhoraram o modelo e, no ES, sofreram com amostra pequena (2.227 registros de treino).
- **O V5 é o melhor modelo puramente preditivo** na escala log e, com smearing consistente, também na escala monetária (R² 0,4957 vs 0,4937 do híbrido).
- **A API usa o híbrido** porque ele entrega precisão equivalente e permite explicar a previsão pelo componente de Mincer. Defender a escolha por **interpretabilidade**, não por precisão superior.

## 4. Limitações a reconhecer proativamente

1. **Fonte:** PNAD anual compatibilizada (1992–2014), não PNAD Contínua. Corrigir no texto antes da defesa.
2. **Ano não incluído:** subestima rendas recentes (resíduo médio +0,15 em log em 2014).
3. **Sem pesos amostrais:** métricas descrevem a amostra, não a população.
4. **Caudas excluídas** (1% e 99%).
5. **Ocupação e ramo** só disponíveis para 1992–2001 e tratados como números.
6. **Smearing inconsistente** na versão original do artigo (V5 = 1,0; híbrido = 1,2539).
7. **Intervalos aproximados** (cobertura 93,1% para nominal de 95%).
8. **R² ≈ 0,59 em log**: renda depende de fatores não observados (habilidade, qualidade da educação, rede de contatos).

## 5. Perguntas difíceis e respostas

**1. "O título fala em renda no Brasil e o texto em PNAD Contínua. Qual é exatamente a base?"**
A consulta usa `basedosdados.br_ibge_pnad.microdados_compatibilizados_pessoa` e `_domicilio`, ou seja, a PNAD anual compatibilizada, não a PNAD Contínua (`br_ibge_pnadc`). Identificamos o ano pelo prefixo do identificador do domicílio, validado em 100% dos registros pelo código da UF: são 19 edições, de 1992 a 2014. Corrigimos a descrição em todo o trabalho.

**2. "Se o ano não foi usado, como o modelo trata rendas de 1992 e de 2014 juntas?"**
Os valores são deflacionados pela própria base, o que remove a inflação, mas não o crescimento real da renda. Sem o ano, o modelo aprende uma relação média do período: superestima 2003–2005 (resíduo −0,155 em log) e subestima 2011–2014 (+0,150). Em uma análise exploratória, adicionar o ano ao modelo linear aumentou o R² log de 0,4415 para 0,4493. É uma limitação declarada e um trabalho futuro.

**3. "Por que o híbrido tem R² original maior se o CatBoost tem R² log maior?"**
Por causa do fator de retransformação, não do modelo. O CatBoost foi retransformado sem correção (fator 1,0) e o híbrido com 1,2539. Com a correção de Duan aplicada igualmente aos dois, o CatBoost tem R² 0,4957 e o híbrido 0,4937 — praticamente iguais. Apresentamos essa análise de sensibilidade (Figura 11).

**4. "O fator de smearing do híbrido está correto?"**
O valor 1,2539 é a média de exp dos resíduos do estágio linear. Para o modelo combinado, o fator de Duan correto é 1,1739, calculado com os resíduos finais. O valor original infla as previsões em cerca de 7%, o que explica o MAE maior do híbrido (R$ 528 vs R$ 506 com o fator correto) e a superestimação de 68,7% dos casos.

**5. "Há vazamento de dados?"**
Não encontramos vazamento que comprometa o teste: o alvo, suas transformações, outras rendas e o identificador do domicílio não são atributos; a imputação é ajustada no treino; o teste não participa de parada antecipada. Como a divisão não foi agrupada por domicílio, 4,4% das linhas do teste têm um morador no treino; removê-las não muda o resultado (R² log 0,5917 vs 0,5913).

**6. "Treinar o CatBoost residual com resíduos dentro da amostra não vaza informação?"**
O estágio linear tem apenas 10 coeficientes estimados com 120 mil observações; seu R² log é 0,440 no treino e 0,442 no teste, isto é, não há sobreajuste e os resíduos dentro e fora da amostra são equivalentes. O teste nunca participa do treinamento de nenhum estágio.

**7. "O seu 'Mincer' é a equação de Mincer?"**
É uma versão estendida. A clássica é ln w = β₀ + β₁S + β₂X + β₃X². Usamos idade² no lugar de experiência² e acrescentamos sexo, região e carteira. Como experiência = idade − estudo − 6, o retorno de um ano de estudo com idade fixa é 0,1695 − 0,0676 ≈ 0,102 (≈ 10,7%), valor próximo ao da literatura para o Brasil.

**8. "R² de 0,59 não é baixo?"**
Para renda individual com dados transversais, não. A renda depende de fatores não observados (habilidade, qualidade da escola, rede de contatos, empresa). O modelo reduz o RMSE em 27% e o MAE em 40% em relação a prever a média, e o ganho em relação ao modelo estrutural é de 15 pontos de R² log.

**9. "Por que a validação cruzada dá valores um pouco menores que o teste?"**
Os modelos da CV são treinados com 80% do treino (≈ 96 mil registros) e sem a parada antecipada na validação; o modelo final usa 120 mil registros. A CV original também usou outra configuração (1.000 iterações, taxa 0,05, 22 atributos) e incluía `id_domicilio`. Refizemos a CV com a especificação final e folds agrupados por domicílio: CatBoost V5 0,5826 ± 0,0043 e híbrido 0,5805 ± 0,0047. O valor de teste (0,5913) fica no limite de média + 2 desvios (0,5912), compatível com o uso de mais dados no modelo final, e o CatBoost supera o híbrido nos 5 folds.

**10. "Os intervalos de confiança são confiáveis?"**
São intervalos aproximados, não calibrados. Cobrem 93,1% das rendas do teste para um nominal de 95%, com assimetria (5,4% abaixo, 1,5% acima) causada pela multiplicação dos limites pelo smearing. Um intervalo calibrado com quantis empíricos dos resíduos de validação atinge 95,0%. Além disso, o σ da API foi estimado no próprio teste.

**11. "O modelo discrimina por sexo e cor?"**
Ele reproduz associações presentes nos dados: homens têm renda prevista cerca de 56% maior, *ceteris paribus*, no componente linear. Isso descreve desigualdade do mercado de trabalho, não um efeito causal, e é a razão pela qual o sistema não deve ser usado para decisões sobre indivíduos.

**12. "A aplicação usa as mesmas codificações do treino?"**
Na auditoria encontramos divergências (cor parda e posição "empregado" estavam com códigos trocados), que foram corrigidas e cobertas por testes. As métricas científicas não foram afetadas, porque são calculadas diretamente sobre a base. Os campos de domicílio do formulário não são usados pelo modelo.

**13. "Por que não usou pesos amostrais?"**
O objetivo é preditivo, não inferencial; ainda assim, sem pesos, a amostra super-representa estratos com maior probabilidade de seleção. Reconhecemos como limitação.

**14. "Por que não fez busca de hiperparâmetros?"**
Houve uma grade inicial (profundidade × taxa de aprendizado) na fase V1; nas versões finais, os ganhos de engenharia de atributos e de tuning foram marginais (V6 < V5). O CatBoost residual atingiu o limite de 1.000 iterações, o que indica que mais iterações poderiam trazer pequeno ganho.

## 6. Sugestões para os slides

1. Trocar "PNAD Contínua" por "PNAD anual compatibilizada (1992–2014)" e incluir um slide de dados com o funil 200.000 → 175.455 → 172.003 → 120.402 / 25.800 / 25.801.
2. Slide de resultados com a Tabela 1 (incluindo baselines) e, logo depois, o gráfico 11 (sensibilidade ao smearing), com a mensagem: "na escala log, ML > Mincer; na escala monetária, CatBoost ≈ Híbrido".
3. Usar o gráfico 06 (erros por decil) para mostrar regressão à média e concentração do erro nas rendas altas.
4. Usar o gráfico 07 (importâncias lado a lado) para mostrar o que o residual aprende além do Mincer.
5. Slide de validade: checklist de vazamento + teste de sensibilidade dos domicílios + hash do teste.
6. Slide de limitações (seção 4) antes das conclusões.
7. Demonstração: capturas em `demonstracao/` (tela inicial, formulário, resultado, Swagger).
8. Evitar afirmar que o híbrido "é melhor"; dizer que é "equivalente e mais interpretável".
