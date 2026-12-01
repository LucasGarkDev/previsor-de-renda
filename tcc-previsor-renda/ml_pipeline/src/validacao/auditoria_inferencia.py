"""Auditoria da correspondência treino x inferência da API (modelo híbrido).

Compara, para perfis representativos, a previsão obtida com:
  (a) os mapeamentos categóricos originais do backend (commit 7d71329);
  (b) os mapeamentos coerentes com os códigos observados na base de treino V3.
Também mede a sensibilidade a ``ocupacao_semana``/``atividade_ramo_negocio_semana``
(variáveis só preenchidas na base para 1992-2001) e confirma que os campos de
domicílio do formulário não alteram a previsão.

Uso (a partir de tcc-previsor-renda/):
    python -m ml_pipeline.src.validacao.auditoria_inferencia
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from ml_pipeline.src.validacao.comum import RESULTS_DIR, ensure_dirs, load_hybrid, load_split, write_json

# Mapeamentos originais do backend (backend/app/core/feature_builder.py, commit 7d71329)
ORIGINAL = {
    "raca_cor": {"branca": "2", "preta": "4", "parda": "6", "amarela": "8", "indigena": "8"},
    "ultimo_grau_frequentado": {
        "fundamental_incompleto": "1", "fundamental_completo": "2", "medio_incompleto": "3",
        "medio_completo": "4", "superior_incompleto": "5", "superior_completo": "6",
    },
    "posicao_ocupacao": {"empregado": "3", "empregador": "1", "conta_propria": "2", "outro": "4"},
}
# Mapeamentos coerentes com a base de treino (evidência em resultados/auditoria_dados.json)
CORRIGIDO = {
    "raca_cor": {"branca": "2", "preta": "4", "parda": "8", "amarela": "6", "indigena": "0"},
    "ultimo_grau_frequentado": {
        "fundamental_incompleto": "4", "fundamental_completo": "4", "medio_incompleto": "5",
        "medio_completo": "5", "superior_incompleto": "6", "superior_completo": "6",
    },
    "posicao_ocupacao": {"empregado": "1", "empregador": "3", "conta_propria": "2", "outro": "4"},
}
REGIAO = {**{u: "1" for u in ["AC", "AM", "AP", "PA", "RO", "RR", "TO"]},
          **{u: "2" for u in ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"]},
          **{u: "3" for u in ["ES", "MG", "RJ", "SP"]}, **{u: "4" for u in ["PR", "RS", "SC"]},
          **{u: "5" for u in ["DF", "GO", "MT", "MS"]}}

PERFIS = {
    "padrao_formulario": dict(idade=30, anos_estudo=11, grau="medio_completo", sexo="masculino", raca="parda",
                              horas=40, posicao="empregado", carteira=True, uf="ES", urbana=True, metro=False),
    "parda_empregada_sp": dict(idade=35, anos_estudo=11, grau="medio_completo", sexo="feminino", raca="parda",
                               horas=44, posicao="empregado", carteira=True, uf="SP", urbana=True, metro=True),
    "branco_conta_propria_superior": dict(idade=45, anos_estudo=16, grau="superior_completo", sexo="masculino",
                                          raca="branca", horas=40, posicao="conta_propria", carteira=False, uf="RJ",
                                          urbana=True, metro=True),
    "preta_sem_carteira_fund_inc": dict(idade=28, anos_estudo=5, grau="fundamental_incompleto", sexo="feminino",
                                        raca="preta", horas=40, posicao="empregado", carteira=False, uf="BA",
                                        urbana=True, metro=False),
    "empregador_superior_pr": dict(idade=50, anos_estudo=16, grau="superior_completo", sexo="masculino", raca="branca",
                                   horas=50, posicao="empregador", carteira=False, uf="PR", urbana=True, metro=False),
}


def build(p: dict, maps: dict, corrigido: bool, ocupacao=1, atividade=17) -> pd.DataFrame:
    uf = p["uf"]
    if corrigido and uf == "TO":
        uf = "GO"
    carteira = ("1" if p["carteira"] else "0")
    if corrigido and p["posicao"] in ("conta_propria", "empregador"):
        carteira = None  # na base, carteira é nula para não empregados
    flag = 1 if carteira == "1" else 0
    idade, est, horas = p["idade"], p["anos_estudo"], p["horas"]
    row = {
        "anos_estudo": est, "ultimo_grau_frequentado": maps["ultimo_grau_frequentado"][p["grau"]],
        "sabe_ler_escrever": "1", "idade": idade, "sexo": "1" if p["sexo"] == "masculino" else "0",
        "raca_cor": maps["raca_cor"][p["raca"]], "trabalhou_semana": "1", "ocupacao_semana": ocupacao,
        "atividade_ramo_negocio_semana": atividade, "posicao_ocupacao": maps["posicao_ocupacao"][p["posicao"]],
        "possui_carteira_assinada": carteira, "horas_trabalhadas_semana": horas, "sigla_uf": uf,
        "regiao": REGIAO[uf], "zona_urbana": 1 if p["urbana"] else 0, "regiao_metropolitana": 1 if p["metro"] else 0,
        "idade_quadrado": idade ** 2, "experiencia_aprox": max(0, idade - est - 6), "idade_x_estudo": idade * est,
        "estudo_x_horas": est * horas, "estudo_x_carteira": float(est * flag), "idade_x_horas": idade * horas,
    }
    return pd.DataFrame([row])


def predict(bundle, df: pd.DataFrame) -> float:
    mincer, residual, smearing = bundle
    m = mincer.predict(df[["anos_estudo", "experiencia_aprox", "idade_quadrado", "sexo", "regiao", "possui_carteira_assinada"]])[0]
    X = df[residual.feature_names_].copy()
    for c in X.select_dtypes(include=["object", "category"]).columns:
        X[c] = X[c].astype(str).fillna("MISSING")
    r = residual.predict(X)[0]
    return math.exp(m + r) * smearing


def main() -> None:
    ensure_dirs()
    bundle = load_hybrid()
    train = load_split("train")
    rows = []
    for nome, p in PERFIS.items():
        orig = predict(bundle, build(p, ORIGINAL, corrigido=False))
        corr = predict(bundle, build(p, CORRIGIDO, corrigido=True))
        corr_nan = predict(bundle, build(p, CORRIGIDO, corrigido=True, ocupacao=np.nan, atividade=np.nan))
        rows.append({
            "perfil": nome, **p,
            "previsao_mapeamento_original_rs": round(orig, 2),
            "previsao_mapeamento_corrigido_rs": round(corr, 2),
            "variacao_pct": round((corr / orig - 1) * 100, 1),
            "previsao_corrigido_ocupacao_atividade_nulas_rs": round(corr_nan, 2),
            "variacao_ocupacao_atividade_nulas_pct": round((corr_nan / corr - 1) * 100, 1),
        })
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS_DIR / "auditoria_inferencia_perfis.csv", index=False)

    # Códigos válidos na base x códigos produzidos pela API
    validos = {c: sorted(train[c].dropna().astype(str).unique().tolist()) for c in ["raca_cor", "ultimo_grau_frequentado", "posicao_ocupacao", "sigla_uf"]}
    atividade = train["atividade_ramo_negocio_semana"].dropna().astype(int)
    resumo = {
        "codigos_validos_na_base": validos,
        "codigos_api_original_fora_da_base": {
            c: sorted(set(ORIGINAL[c].values()) - set(validos[c])) for c in ORIGINAL
        },
        "codigos_api_corrigida_fora_da_base": {
            c: sorted(set(CORRIGIDO[c].values()) - set(validos[c])) for c in CORRIGIDO
        },
        "uf_TO_na_base": "TO" in validos["sigla_uf"],
        "atividade_ramo_negocio_semana": {
            "pct_nulo_treino": float(train["atividade_ramo_negocio_semana"].isna().mean() * 100),
            "faixa_codigos": [int(atividade.min()), int(atividade.max())],
            "codigos_11_a_25_presentes": sorted(int(v) for v in atividade.unique() if 11 <= v <= 25),
        },
        "campos_do_formulario_nao_usados_pelo_modelo": [
            "total_pessoas", "quantidade_comodos", "quantidade_dormitorios", "possui_agua_rede", "tipo_esgoto",
            "lixo_coletado", "possui_iluminacao_eletrica", "possui_geladeira", "possui_tv", "possui_fogao", "possui_radio",
        ],
        "perfis": rows,
    }
    write_json(resumo, RESULTS_DIR / "auditoria_inferencia.json")
    pd.set_option("display.width", 220)
    print(df[["perfil", "previsao_mapeamento_original_rs", "previsao_mapeamento_corrigido_rs", "variacao_pct",
              "previsao_corrigido_ocupacao_atividade_nulas_rs", "variacao_ocupacao_atividade_nulas_pct"]].to_string())
    print({k: v for k, v in resumo.items() if k not in ("perfis", "codigos_validos_na_base")})


if __name__ == "__main__":
    main()
