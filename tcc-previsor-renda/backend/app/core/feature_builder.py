from __future__ import annotations

import pandas as pd

from backend.app.schemas.predict import PredictInput

# Os códigos abaixo seguem a codificação da base de treino
# (basedosdados.br_ibge_pnad.microdados_compatibilizados_pessoa, base V3).
# Evidência: docs/validacao_cientifica/resultados/auditoria_dados.json
# (frequências, renda mediana e cruzamentos por código).

# PNAD anual: 0 indígena, 2 branca, 4 preta, 6 amarela, 8 parda
# (na base V3: "8" = 42,9% e "6" = 0,4% dos registros).
RACA_COR_MAP = {
    "branca": "2",
    "preta": "4",
    "parda": "8",
    "amarela": "6",
    "indigena": "0",
}

# A variável é o "último curso frequentado", não o nível concluído.
# Códigos do sistema atual: 4 fundamental regular (anos de estudo 2-8),
# 5 médio regular (10-11), 6 superior (13-16). A completude é informada
# por anos_estudo.
GRAU_FREQUENTADO_MAP = {
    "fundamental_incompleto": "4",
    "fundamental_completo": "4",
    "medio_incompleto": "5",
    "medio_completo": "5",
    "superior_incompleto": "6",
    "superior_completo": "6",
}

# Na base: "1" empregado (71,5%, único código com carteira definida),
# "2" conta própria, "3" empregador. "4" não ocorre na base.
POSICAO_OCUPACAO_MAP = {
    "empregado": "1",
    "empregador": "3",
    "conta_propria": "2",
    "outro": "4",
}

# Na base, possui_carteira_assinada é nula para conta própria e empregador.
POSICOES_SEM_CARTEIRA = {"empregador", "conta_propria"}

# A base compatibilizada agrega Tocantins a Goiás (sigla_uf "GO", região "5").
UF_COMPATIBILIZADA = {"TO": "GO"}


def build_model_features(data: PredictInput) -> pd.DataFrame:
    idade = data.idade
    anos_estudo = data.anos_estudo
    experiencia_aprox = max(0, idade - anos_estudo - 6)
    idade_quadrado = idade ** 2
    horas_trabalhadas = data.horas_trabalhadas_semana
    sigla_uf = data.sigla_uf.upper()
    _map_regiao(sigla_uf)  # valida a UF informada
    sigla_uf_modelo = UF_COMPATIBILIZADA.get(sigla_uf, sigla_uf)

    if data.posicao_ocupacao in POSICOES_SEM_CARTEIRA:
        carteira = None
    else:
        carteira = "1" if data.possui_carteira_assinada else "0"
    carteira_flag = 1 if carteira == "1" else 0

    features = {
        "anos_estudo": anos_estudo,
        "ultimo_grau_frequentado": GRAU_FREQUENTADO_MAP[data.ultimo_grau_frequentado],
        "sabe_ler_escrever": "1" if data.sabe_ler_escrever else "0",
        "idade": idade,
        "sexo": "1" if data.sexo == "masculino" else "0",
        "raca_cor": RACA_COR_MAP[data.raca_cor],
        "trabalhou_semana": "1" if data.trabalhou_semana else "0",
        "ocupacao_semana": 1 if data.ocupacao_semana else 0,
        "atividade_ramo_negocio_semana": data.atividade_ramo_negocio_semana,
        "posicao_ocupacao": POSICAO_OCUPACAO_MAP[data.posicao_ocupacao],
        "possui_carteira_assinada": carteira,
        "horas_trabalhadas_semana": horas_trabalhadas,
        "sigla_uf": sigla_uf_modelo,
        "regiao": _map_regiao(sigla_uf_modelo),
        "zona_urbana": 1 if data.zona_urbana else 0,
        "regiao_metropolitana": 1 if data.regiao_metropolitana else 0,
        "idade_quadrado": idade_quadrado,
        "experiencia_aprox": experiencia_aprox,
        "idade_x_estudo": idade * anos_estudo,
        "estudo_x_horas": anos_estudo * horas_trabalhadas,
        "estudo_x_carteira": float(anos_estudo * carteira_flag),
        "idade_x_horas": idade * horas_trabalhadas,
    }

    return pd.DataFrame([features])


def _map_regiao(sigla_uf: str) -> str:
    norte = {"AC", "AM", "AP", "PA", "RO", "RR", "TO"}
    nordeste = {"AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"}
    sudeste = {"ES", "MG", "RJ", "SP"}
    sul = {"PR", "RS", "SC"}
    centro_oeste = {"DF", "GO", "MT", "MS"}

    if sigla_uf in norte:
        return "1"
    if sigla_uf in nordeste:
        return "2"
    if sigla_uf in sudeste:
        return "3"
    if sigla_uf in sul:
        return "4"
    if sigla_uf in centro_oeste:
        return "5"

    raise ValueError(f"UF invalida: {sigla_uf}")
