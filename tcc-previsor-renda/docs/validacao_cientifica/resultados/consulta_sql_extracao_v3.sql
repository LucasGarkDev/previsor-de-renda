-- Consulta reconstruída a partir de ml_pipeline/src/data/extract_bigquery_merged_v3.py::build_query()
-- (montagem da string apenas; NÃO executada nesta auditoria). ORDER BY RAND() não tem semente:
-- uma nova execução produziria outra amostra. A amostra usada está persistida em data/processed/v3/.
SELECT
    p.id_domicilio,
    p.anos_estudo AS anos_estudo,
    p.ultimo_grau_frequentado AS ultimo_grau_frequentado,
    p.sabe_ler_escrever AS sabe_ler_escrever,
    p.idade AS idade,
    p.sexo AS sexo,
    p.raca_cor AS raca_cor,
    p.trabalhou_semana AS trabalhou_semana,
    p.ocupacao_semana AS ocupacao_semana,
    p.atividade_ramo_negocio_semana AS atividade_ramo_negocio_semana,
    p.posicao_ocupacao AS posicao_ocupacao,
    p.possui_carteira_assinada AS possui_carteira_assinada,
    p.horas_trabalhadas_semana AS horas_trabalhadas_semana,
    p.sigla_uf AS sigla_uf,
    p.id_regiao AS regiao,
    d.zona_urbana AS zona_urbana,
    d.regiao_metropolitana AS regiao_metropolitana,
    p.renda_mensal_ocupacao_principal_deflacionado AS renda_mensal_ocupacao_principal_deflacionado
FROM `basedosdados.br_ibge_pnad.microdados_compatibilizados_pessoa` p
LEFT JOIN `basedosdados.br_ibge_pnad.microdados_compatibilizados_domicilio` d
    ON p.id_domicilio = d.id_domicilio
WHERE p.idade >= 18 AND p.trabalhou_semana = '1'
ORDER BY RAND()
LIMIT 200000
