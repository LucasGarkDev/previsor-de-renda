# Relatorio Parcial - Projeto de Diplomacao 1

**Trabalho:** Previsor de Renda Individual com Microdados da PNAD Continua  
**Disciplina:** Projeto de Diplomacao 1  
**Discente:** Lucas Garcia de Souza  
**Periodo considerado:** janeiro de 2026 a 06 de julho de 2026  
**Status geral:** desenvolvimento tecnico, experimental e sistêmico em estágio avançado; pendência principal na consolidação da escrita final do TCC.

---

## 1. Apresentacao

Este relatorio parcial apresenta o que foi desenvolvido no Trabalho de Conclusao de Curso desde o inicio do ano ate o momento atual. O trabalho tem como tema o desenvolvimento de um sistema preditivo para estimar a renda mensal do trabalho principal de individuos brasileiros, utilizando microdados da PNAD Continua, tecnicas de Machine Learning, modelagem econometrica e uma aplicacao web para disponibilizacao das previsoes.

O projeto evoluiu de uma proposta inicial de modelagem preditiva para uma solucao completa composta por:

- pipeline reprodutivel de dados e modelagem;
- comparacao experimental entre modelos lineares, modelos de boosting e modelo hibrido;
- analise metodologica dos resultados e limitacoes;
- backend em Python/FastAPI para inferencia;
- frontend em React para interacao com usuario;
- documentacao tecnica de dados, metodologia, arquitetura, API e resultados.

No estado atual, a parte tecnica do projeto encontra-se essencialmente desenvolvida. A principal pendencia restante e a escrita final e consolidada do texto academico, pois ja existem rascunhos, relatorios tecnicos e material de apoio, mas ainda falta transformar esse conjunto em uma versao final revisada do TCC.

---

## 2. Tema e objetivo do trabalho

O tema definido para o TCC e a previsao da renda mensal do trabalho principal a partir de caracteristicas socioeconomicas, demograficas, educacionais, ocupacionais e geograficas dos individuos presentes na PNAD Continua.

O objetivo geral do trabalho e desenvolver e avaliar um sistema capaz de estimar a renda mensal de um individuo com base em variaveis observaveis, comparando abordagens tradicionais de modelagem econometrica com algoritmos modernos de Machine Learning.

Os objetivos especificos trabalhados ao longo do projeto foram:

- extrair, organizar e documentar os dados da PNAD Continua;
- definir a variavel alvo e as variaveis explicativas de forma metodologicamente defensavel;
- criar um pipeline modular e reprodutivel de processamento, treinamento e avaliacao;
- estabelecer modelos baseline para comparacao;
- testar modelos nao lineares e algoritmos de boosting;
- avaliar a possibilidade de um modelo hibrido, combinando a estrutura economica da equacao de Mincer com Machine Learning residual;
- analisar desempenho, estabilidade, interpretabilidade e limitacoes dos modelos;
- construir uma API para disponibilizar o modelo treinado;
- desenvolver uma interface web para permitir simulacoes por usuarios nao tecnicos;
- documentar a metodologia, arquitetura, contratos e resultados.

---

## 3. Planejamento inicial

O planejamento inicial do TCC foi estruturado em torno de um cronograma de aproximadamente 17 semanas, com atividades voltadas a duas frentes principais: modelagem de dados e desenvolvimento de software.

Na frente de modelagem, o cronograma previa:

- revisar o pipeline existente de features, target e metricas;
- definir um baseline cientifico formal;
- anotar abordagens alternativas, como quantis, ensembles e segmentacao;
- definir criterios objetivos de melhoria, como RMSE, estabilidade e interpretabilidade;
- verificar heterocedasticidade, outliers e vies regional;
- testar novas features, interacoes, normalizacoes e agrupamentos;
- treinar ao menos duas variantes de modelo;
- escolher o modelo candidato final;
- testar estabilidade do modelo por subamostras e regioes;
- identificar limites claros da modelagem;
- documentar os experimentos realizados;
- revisar a narrativa metodologica e preparar a estrutura dos capitulos.

Na frente de software, o cronograma previa:

- revisar a arquitetura frontend/backend;
- definir a stack de containerizacao com Docker e Docker Compose;
- melhorar o layout e a responsividade do frontend;
- criar Dockerfile do backend;
- criar Dockerfile do frontend;
- testar os containers localmente;
- criar o `docker-compose.yml`;
- subir a aplicacao completa em ambiente local;
- documentar a arquitetura da aplicacao;
- revisar a documentacao tecnica da API, contratos e execucao.

Grande parte dessas atividades foi realizada. O que permaneceu como pendencia principal foi a escrita academica final, isto e, a transformacao dos documentos tecnicos, rascunhos e resultados em um texto final revisado, formatado e coeso para entrega.

---

## 4. Atividades realizadas

### 4.1 Organizacao inicial do projeto

No inicio do ano, o trabalho foi organizado a partir do anteprojeto, do planejamento geral e do cronograma. Nessa fase, foram consolidados o problema, a motivacao, a justificativa e o escopo tecnico do TCC.

O planejamento inicial definiu que o trabalho nao seria apenas um estudo de modelos, mas um projeto aplicado de Sistemas de Informacao, envolvendo:

- revisao conceitual sobre renda, capital humano e equacao de Mincer;
- comparacao entre modelos econometricos e Machine Learning;
- construcao de pipeline de dados;
- avaliacao experimental;
- desenvolvimento de uma aplicacao completa com backend e frontend.

Tambem foi produzido um rascunho amplo do texto do TCC, contendo partes de introducao, referencial teorico, metodologia, resultados, conclusao e trabalhos futuros. Esse material serviu como base para a escrita, mas ainda nao corresponde a versao final revisada.

### 4.2 Definicao da base de dados e contrato de dados

A fonte de dados definida foi a PNAD Continua, acessada pela plataforma Base dos Dados via BigQuery. O projeto documentou a origem dos dados, a unidade de analise, a variavel alvo e as variaveis explicativas.

A unidade de analise definida foi o individuo ocupado. A variavel alvo escolhida foi:

`renda_mensal_ocupacao_principal_deflacionado`

Foram consideradas variaveis relacionadas a:

- capital humano: escolaridade, alfabetizacao e grau frequentado;
- experiencia e ciclo de vida: idade, idade ao quadrado e experiencia aproximada;
- demografia: sexo e raca/cor;
- mercado de trabalho: ocupacao, setor de atividade, posicao na ocupacao, carteira assinada e horas trabalhadas;
- contexto geografico: UF, regiao, zona urbana e regiao metropolitana;
- contexto domiciliar em experimentos especificos: infraestrutura, bens e caracteristicas do domicilio.

Tambem foram documentadas variaveis excluidas ou tratadas com cuidado por risco de vazamento de informacao, como variaveis de renda, identificadores e proxies diretos da variavel alvo.

### 4.3 Snapshot inicial dos dados

Foi registrado um snapshot inicial da base em 07/01/2026, com:

- 3.601 registros antes da limpeza;
- 3.350 registros apos transformacao;
- divisao em treino, validacao e teste:
  - treino: 2.344 registros;
  - validacao: 503 registros;
  - teste: 503 registros.

Essa primeira versao permitiu validar o pipeline e iniciar a comparacao entre modelos.

Posteriormente, a base evoluiu para versoes mais maduras do pipeline, especialmente a versao `v3`, usada nos experimentos consolidados. A documentacao registra o conjunto de teste `data/processed/v3/test.parquet`, com 25.801 observacoes, 24 colunas e hash MD5 `9630ddbb831589d2dd50c586b7201ab5`, garantindo rastreabilidade e reprodutibilidade da avaliacao.

### 4.4 Implementacao do pipeline de Machine Learning

Foi implementado um pipeline modular em `ml_pipeline`, separado em componentes de:

- extracao de dados;
- transformacao;
- engenharia de atributos;
- divisao treino/validacao/teste;
- treinamento de modelos;
- avaliacao;
- interpretabilidade;
- exportacao de artefatos.

A estrutura criada permite reproduzir os experimentos e alterar modelos ou features sem reescrever todo o fluxo. Tambem foram criados scripts auxiliares para diagnostico da base, verificacao de colunas, distribuicao anual, assinatura do dataset e inspecao de features.

Entre as principais etapas tecnicas implementadas estao:

- limpeza e filtragem de individuos validos;
- remocao de variaveis com vazamento de target;
- criacao de variaveis derivadas, como idade ao quadrado e experiencia aproximada;
- criacao de interacoes, como idade x estudo, estudo x horas e estudo x carteira;
- transformacao logaritmica da renda para treinamento;
- retransformacao para a escala original com correcao por smearing;
- validacao cruzada para avaliar estabilidade;
- comparacao padronizada entre modelos.

---

## 5. Historico dos modelos desenvolvidos

### 5.1 Primeira fase: modelos baseline e boosting inicial

A primeira fase teve como objetivo validar o pipeline e estabelecer comparacoes iniciais.

Foram avaliados:

- ElasticNet;
- HistGradientBoostingRegressor;
- XGBoost Regressor;
- CatBoost Regressor.

O ElasticNet foi usado como baseline linear regularizado. Ele apresentou desempenho moderado, mas cumpriu o papel de referencia inicial e mostrou que variaveis como escolaridade, idade, horas trabalhadas e regiao tinham comportamento coerente.

Na primeira comparacao formal, os resultados no conjunto de teste foram:

| Modelo | RMSE | MAE | R2 |
| --- | ---: | ---: | ---: |
| ElasticNet | 2.471,84 | 1.573,68 | 0,1802 |
| HistGradientBoosting | 2.420,11 | 1.503,42 | 0,2140 |
| XGBoost | 2.512,33 | 1.545,02 | 0,1541 |
| CatBoost | 2.386,92 | 1.471,60 | 0,2356 |

Nessa etapa, o CatBoost apresentou o melhor resultado entre os modelos testados, principalmente por lidar melhor com variaveis categoricas sem depender de One-Hot Encoding.

### 5.2 Segunda fase: enriquecimento contextual e risco de proxy leakage

Em seguida, foi testado um pipeline contextual com inclusao de variaveis domiciliares. O objetivo era verificar se informacoes do domicilio melhorariam a previsao de renda.

Foram integradas informacoes de pessoa e domicilio por meio de `id_domicilio`, criando features como:

- densidade domiciliar;
- infraestrutura;
- bens duraveis;
- interacao entre escolaridade e zona urbana.

O ElasticNet V2 apresentou R2 de 0,5904, indicando ganho relevante. Entretanto, o CatBoost V2 apresentou R2 de 0,9950, valor extremamente alto para um problema de renda individual. Esse resultado foi interpretado criticamente como possivel proxy leakage, pois o `id_domicilio` poderia permitir memorizacao indireta de padroes socioeconomicos.

A decisao metodologica foi tratar esse experimento como um limite superior artificial e remover o identificador do treinamento dos modelos posteriores. Essa etapa foi importante porque demonstrou maturidade metodologica: o projeto nao aceitou automaticamente o melhor resultado numerico quando ele nao era defensavel cientificamente.

### 5.3 Terceira fase: CatBoost V5, V6, V7 e tentativa V8

Com a base consolidada, o CatBoost passou a ser explorado em versoes mais maduras.

A versao CatBoost V5 Global apresentou os seguintes resultados:

| Metrica | Escala log | Escala original |
| --- | ---: | ---: |
| R2 | 0,5913 | 0,4635 |
| RMSE | 0,5721 | 934,09 |
| MAE | 0,4330 | 482,82 |

Foram testadas versoes seguintes com interacoes nao lineares e estruturais:

- V6: interacoes como idade ao quadrado, experiencia aproximada e idade x estudo;
- V7: interacoes como estudo x horas, estudo x carteira e idade x horas;
- tentativa V8: investigacao de abordagem multi-ano.

As versoes V6 e V7 apresentaram ganhos marginais, indicando que o CatBoost ja capturava boa parte das nao linearidades automaticamente. A tentativa V8 mostrou que a tabela utilizada nao possuia colunas temporais adequadas para uma modelagem multi-ano direta, reforcando que o limite do modelo estava mais relacionado a informacoes nao observadas do que a simples ajuste de parametros.

### 5.4 Modelo estrutural baseado em Mincer

Para fortalecer a fundamentacao economica, foi implementado um modelo estrutural baseado na equacao de Mincer. Esse modelo utiliza variaveis como escolaridade, experiencia aproximada, idade ao quadrado, sexo, regiao e carteira assinada.

Os resultados registrados foram:

| Modelo | R2 log | R2 original | RMSE original | MAE original |
| --- | ---: | ---: | ---: | ---: |
| Mincer | 0,4415 | 0,3513 | 1.027,06 | 592,63 |

O modelo Mincer apresentou desempenho inferior aos modelos de Machine Learning, mas teve papel importante por ser interpretavel, teoricamente fundamentado e adequado para comparacao academica.

### 5.5 Modelo hibrido Mincer + CatBoost residual

A partir do modelo estrutural, foi implementado um modelo hibrido. A ideia foi combinar:

- um componente estrutural interpretavel, baseado na equacao de Mincer;
- um componente nao linear, no qual o CatBoost aprende os residuos deixados pelo modelo estrutural.

A recombinacao do modelo foi feita em escala logaritmica e depois convertida para reais com smearing:

```text
log(y_pred) = predicao_mincer + predicao_residual_catboost
y_pred = exp(log(y_pred)) * smearing
```

O resultado oficial do Hybrid V1 foi:

| Modelo | R2 log | R2 original | RMSE original | MAE original |
| --- | ---: | ---: | ---: | ---: |
| Hybrid V1 | 0,5889 | 0,4906 | 910,17 | 528,32 |

Na comparacao final:

| Modelo | R2 log | R2 original |
| --- | ---: | ---: |
| CatBoost V5 | 0,5913 | 0,4635 |
| Hybrid V1 | 0,5889 | 0,4906 |

O CatBoost puro foi ligeiramente superior no espaco logaritmico, mas o modelo hibrido apresentou melhor R2 e menor RMSE na escala original. Alem disso, o hibrido e mais defensavel academicamente por preservar a interpretabilidade economica do componente estrutural e usar o Machine Learning para capturar a parte residual nao linear.

Por esse motivo, o backend atual foi estruturado para usar o modelo hibrido Mincer + CatBoost residual.

---

## 6. Interpretabilidade e analise dos resultados

Foram realizadas analises de importancia de variaveis e SHAP para verificar se os modelos estavam aprendendo relacoes coerentes.

As variaveis mais relevantes identificadas ao longo dos experimentos foram:

- anos de estudo;
- ultimo grau frequentado;
- idade e idade ao quadrado;
- horas trabalhadas por semana;
- regiao e UF;
- posicao na ocupacao;
- carteira assinada;
- setor de atividade;
- sexo e raca/cor.

Os resultados foram consistentes com a literatura de capital humano e com a discussao da equacao de Mincer. Escolaridade, experiencia, formalizacao, localizacao e jornada de trabalho apareceram como fatores relevantes para a previsao.

Tambem foi documentado que as previsoes nao devem ser interpretadas como relacoes causais. O modelo estima renda com base em padroes estatisticos observados, mas nao prova que uma variavel causa diretamente aumento ou reducao de renda.

---

## 7. Desenvolvimento do sistema

### 7.1 Backend

Foi desenvolvido um backend em Python com FastAPI. A API possui:

- endpoint de saude: `GET /health`;
- endpoint de predicao: `POST /predict`;
- validacao de entrada com Pydantic;
- servico de carregamento dos modelos;
- servico de predicao;
- construcao de features no backend.

O backend carrega os artefatos:

- `mincer_hybrid_v1.pkl`;
- `catboost_residual_v1.cbm`;
- `smearing_hybrid_v1.pkl`.

A resposta do endpoint inclui:

- renda estimada;
- intervalo provavel;
- erro medio do modelo;
- observacao metodologica sobre a estimativa.

Essa estrutura separa treinamento e inferencia. O backend nao treina modelos em tempo real; ele apenas recebe os dados, valida a entrada, monta as features no formato esperado e executa a predicao.

### 7.2 Frontend

Foi desenvolvido um frontend em React, organizado em componentes de formulario e resultado. A interface coleta informacoes em blocos:

- demografia e escolaridade;
- trabalho;
- localizacao;
- domicilio.

O sistema envia os dados para a API e apresenta:

- renda estimada em reais;
- faixa provavel;
- erro medio do modelo;
- observacao explicativa.

Tambem foram implementados estados de carregamento e erro, alem de uma tela de resultado separada para facilitar a leitura da previsao.

### 7.3 Containerizacao

Foram criados arquivos de containerizacao:

- `Dockerfile.backend`;
- `Dockerfile.frontend`;
- `docker-compose.yml`;
- configuracao Nginx para servir o frontend.

O `docker-compose.yml` define:

- backend na porta `8000`;
- frontend na porta `8080`;
- dependencia do frontend em relacao ao backend.

Essa etapa atende ao planejamento inicial de preparar a aplicacao para execucao local integrada.

---

## 8. Documentacao produzida

Ao longo do projeto, foram produzidos varios documentos tecnicos e academicos:

- anteprojeto;
- planejamento inicial do TCC;
- cronograma de atividades;
- contrato de dados;
- snapshot dos dados;
- metodologia;
- arquitetura de software;
- contrato da API de predicao;
- referencias de bases BigQuery;
- relatorios individuais dos modelos;
- relatorios comparativos;
- relatorio de evolucao do modelo hibrido;
- rascunho amplo de escrita do TCC.

Essa documentacao registra as decisoes tomadas e permite reconstruir a evolucao do trabalho desde o inicio do ano.

Apesar disso, a escrita final ainda precisa ser consolidada. O material existe em forma de rascunhos, relatorios parciais e documentacao tecnica, mas ainda falta organizar tudo em uma versao unica, com linguagem academica uniforme, referencias revisadas, formatacao final, tabelas e figuras selecionadas.

---

## 9. Comparacao entre cronograma previsto e realizado

| Atividade prevista | Situacao atual |
| --- | --- |
| Revisar pipeline de features, target e metricas | Realizado |
| Definir baseline cientifico formal | Realizado |
| Definir criterios de melhoria por RMSE, estabilidade e interpretabilidade | Realizado |
| Testar novas features e interacoes | Realizado |
| Treinar ao menos duas variantes de modelo | Realizado, com diversas variantes treinadas |
| Comparar modelos lineares, boosting e CatBoost | Realizado |
| Escolher modelo candidato final | Realizado, com adocao do modelo hibrido no sistema |
| Testar estabilidade do modelo | Realizado por validacao cruzada; analises adicionais podem ser aprofundadas |
| Identificar limites claros do modelo | Realizado |
| Documentar experimentos | Realizado em multiplos relatorios |
| Revisar arquitetura frontend/backend | Realizado |
| Criar backend com API | Realizado |
| Criar frontend em React | Realizado |
| Criar Dockerfile do backend | Realizado |
| Criar Dockerfile do frontend | Realizado |
| Criar `docker-compose.yml` | Realizado |
| Documentar arquitetura e contrato da API | Realizado |
| Preparar README/documentacao tecnica | Parcialmente realizado |
| Consolidar escrita final do TCC | Pendente |

De forma geral, o cronograma tecnico foi cumprido e ate ampliado, pois foram implementadas varias versoes adicionais de modelos, analises de vazamento, modelo hibrido e aplicacao completa. A parte que nao ficou pronta ate o momento foi a escrita final consolidada.

---

## 10. Estado atual do projeto

Atualmente, o projeto possui:

- problema e tema definidos;
- base de dados escolhida e documentada;
- pipeline de dados implementado;
- pipeline de modelagem implementado;
- historico de experimentos documentado;
- modelo final selecionado e integrado;
- backend funcional estruturado em FastAPI;
- frontend funcional estruturado em React;
- containerizacao preparada;
- documentacao tecnica produzida;
- rascunhos academicos iniciados.

A situacao atual pode ser resumida da seguinte forma:

| Frente | Estado |
| --- | --- |
| Definicao do tema | Concluida |
| Dados | Concluidos para o escopo atual |
| Pipeline de ML | Concluido |
| Modelagem | Concluida para o escopo atual |
| Modelo hibrido | Implementado |
| Backend | Implementado |
| Frontend | Implementado |
| Docker/execucao local | Implementado |
| Documentacao tecnica | Produzida |
| Escrita final do TCC | Pendente |

---

## 11. Limitacoes reconhecidas

O trabalho tambem documenta limitacoes importantes:

- a renda individual depende de fatores nao observaveis, como habilidade, reputacao, qualidade da firma, networking e oportunidades locais;
- os dados utilizados nao permitem inferencia causal direta;
- o modelo nao deve ser interpretado como deterministico, mas como uma estimativa estatistica;
- a analise de fairness e vies por grupos ainda pode ser aprofundada;
- a aplicacao foi preparada para execucao local, mas o deploy publico em producao nao faz parte do escopo concluido;
- a escrita final ainda precisa consolidar metodologia, resultados, discussao e conclusao em um texto academico unico.

Essas limitacoes nao invalidam o trabalho realizado. Elas delimitam corretamente o escopo do TCC e indicam caminhos para evolucao futura.

---

## 12. Proximas atividades

Como a parte tecnica esta praticamente concluida, as proximas atividades devem se concentrar na escrita final.

As tarefas restantes sao:

1. consolidar o texto final do TCC a partir dos rascunhos existentes;
2. transformar os relatorios de modelos em um capitulo de resultados coeso;
3. revisar a metodologia para alinhar dataset, modelos, metricas e escolhas finais;
4. incluir a arquitetura do sistema como parte do capitulo de desenvolvimento;
5. selecionar tabelas e graficos mais importantes;
6. revisar citacoes e referencias;
7. padronizar linguagem academica e formatacao;
8. escrever uma conclusao que destaque as contribuicoes tecnica, metodologica e sistemica do projeto.

Nao ha necessidade de uma nova rodada grande de desenvolvimento para cumprir o escopo atual. O principal esforco restante e de organizacao, revisao e escrita.

---

## 13. Conclusao parcial

Desde o inicio do ano, o TCC evoluiu de uma proposta planejada para um projeto tecnico completo. Foram desenvolvidos o pipeline de dados, a engenharia de atributos, os modelos comparativos, a analise critica dos resultados, o modelo hibrido final, o backend de inferencia, o frontend de simulacao e a containerizacao da aplicacao.

O trabalho tambem produziu documentacao tecnica suficiente para sustentar a escrita academica: contratos de dados e API, metodologia, arquitetura, relatorios de experimentos e relatorios de evolucao dos modelos. A principal pendencia e transformar esse material em uma versao final do texto, com organizacao academica, revisao de linguagem, formatacao e integracao dos capitulos.

Assim, para a disciplina de Projeto de Diplomacao 1, o andamento do projeto pode ser considerado tecnicamente avancado e consistente. O desenvolvimento pratico e experimental foi realizado; a etapa restante e a consolidacao da escrita final do TCC.

