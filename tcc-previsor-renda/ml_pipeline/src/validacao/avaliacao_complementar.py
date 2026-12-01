"""Reprodução das métricas finais e análises complementares no conjunto de teste V3.

Reutiliza os artefatos persistidos (nenhum retreinamento dos modelos finais):
    artifacts/mincer_v1/{model,smearing}.joblib
    models/catboost_v5_global.joblib
    models/{mincer_hybrid_v1.pkl, catboost_residual_v1.cbm, smearing_hybrid_v1.pkl}

Saídas em docs/validacao_cientifica/resultados/.

Uso (a partir de tcc-previsor-renda/):
    python -m ml_pipeline.src.validacao.avaliacao_complementar
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from catboost import Pool
from scipy import stats
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from ml_pipeline.src.validacao.comum import (
    MODEL_LABELS,
    MODELS,
    RESULTS_DIR,
    TARGET,
    duan_smearing,
    ensure_dirs,
    load_catboost_v5,
    load_hybrid,
    load_mincer_v1,
    load_split,
    metrics,
    mincer_v1_subset_mask,
    predict_hybrid_components,
    predict_mincer_v1_log,
    predict_v5_log,
    prepare_hybrid_frames,
    prepare_v5_features,
    survey_year,
    write_json,
)

# Valores atualmente apresentados no artigo (referência para conferência)
ARTIGO = {
    "mincer_v1": {"r2_log": 0.4415, "r2": 0.3513, "rmse": 1027.06, "mae": 592.63},
    "catboost_v5": {"r2_log": 0.5913, "r2": 0.4635, "rmse": 934.09, "mae": 482.82},
    "hibrido_v1": {"r2_log": 0.5889, "r2": 0.4906, "rmse": 910.17, "mae": 528.32},
}

# Constantes usadas pela API (backend/app/services/predict_service.py)
API_SIGMA_LOG = 0.5737
API_Z = 1.96


def _row(modelo, conjunto, variante, smearing, m):
    return {"modelo": modelo, "conjunto": conjunto, "variante": variante, "smearing": smearing, **m}


def residual_summary(name, y, pred, y_log, pred_log):
    r = y - pred              # >0: subestimação ; <0: superestimação
    rl = y_log - pred_log
    # Teste de Breusch-Pagan (versão de Koenker) com o valor previsto como regressor
    X = np.column_stack([np.ones_like(pred), pred])
    beta, *_ = np.linalg.lstsq(X, r ** 2, rcond=None)
    fitted = X @ beta
    ss_res = np.sum((r ** 2 - fitted) ** 2)
    ss_tot = np.sum((r ** 2 - np.mean(r ** 2)) ** 2)
    r2_aux = 1 - ss_res / ss_tot
    lm = len(r) * r2_aux
    # mesma estatística na escala log
    Xl = np.column_stack([np.ones_like(pred_log), pred_log])
    bl, *_ = np.linalg.lstsq(Xl, rl ** 2, rcond=None)
    fl = Xl @ bl
    r2l = 1 - np.sum((rl ** 2 - fl) ** 2) / np.sum((rl ** 2 - np.mean(rl ** 2)) ** 2)
    jb = stats.jarque_bera(rl)
    return {
        "modelo": name,
        "n": len(r),
        "residuo_medio_rs": float(np.mean(r)),
        "residuo_mediano_rs": float(np.median(r)),
        "desvio_padrao_residuo_rs": float(np.std(r)),
        "residuo_medio_log": float(np.mean(rl)),
        "residuo_mediano_log": float(np.median(rl)),
        "desvio_padrao_residuo_log": float(np.std(rl)),
        "assimetria_residuo_log": float(stats.skew(rl)),
        "curtose_excesso_residuo_log": float(stats.kurtosis(rl)),
        "pct_superestimados": float(np.mean(pred > y) * 100),
        "pct_subestimados": float(np.mean(pred < y) * 100),
        "bp_koenker_lm_rs": float(lm),
        "bp_koenker_p_rs": float(stats.chi2.sf(lm, 1)),
        "bp_koenker_lm_log": float(len(rl) * r2l),
        "bp_koenker_p_log": float(stats.chi2.sf(len(rl) * r2l, 1)),
        "spearman_abs_residuo_vs_previsto_rs": float(stats.spearmanr(np.abs(r), pred).statistic),
        "spearman_abs_residuo_vs_previsto_log": float(stats.spearmanr(np.abs(rl), pred_log).statistic),
        "jarque_bera_log": float(jb.statistic),
        "jarque_bera_p_log": float(jb.pvalue),
    }


def band_table(y, preds: dict, n_bands: int, label: str) -> pd.DataFrame:
    bands, edges = pd.qcut(y, q=n_bands, labels=False, retbins=True, duplicates="drop")
    rows = []
    for b in range(len(edges) - 1):
        sel = bands == b
        for name, p in preds.items():
            err = p[sel] - y[sel]  # erro com sinal: >0 superestima
            rows.append({
                "estrategia": label,
                "faixa": b + 1,
                "limite_inferior_rs": float(edges[b]),
                "limite_superior_rs": float(edges[b + 1]),
                "modelo": name,
                "n": int(sel.sum()),
                "renda_media_observada": float(y[sel].mean()),
                "renda_media_prevista": float(p[sel].mean()),
                "mae": float(np.mean(np.abs(err))),
                "rmse": float(np.sqrt(np.mean(err ** 2))),
                "erro_medio_com_sinal": float(np.mean(err)),
                "erro_percentual_absoluto_medio": float(np.mean(np.abs(err) / y[sel]) * 100),
                "tendencia": "superestima" if np.mean(err) > 0 else "subestima",
            })
    return pd.DataFrame(rows)


def main() -> None:
    ensure_dirs()
    train, val, test = load_split("train"), load_split("validation"), load_split("test")
    y = test[TARGET].values
    y_log = np.log(y)
    summary: dict = {}

    # ------------------------------------------------------------------
    # 1. Predições com os artefatos finais (procedimento original)
    # ------------------------------------------------------------------
    mv1, s_mv1 = load_mincer_v1()
    mask_v1 = mincer_v1_subset_mask(test).values
    p_mv1_log = predict_mincer_v1_log(mv1, test[mask_v1])

    v5 = load_catboost_v5()
    p_v5_log = predict_v5_log(v5, test)
    s_v5_stored = float(v5["smearing_factor"])

    hm, hr, s_h_stored = load_hybrid()
    h_m_log, h_r_log = predict_hybrid_components(hm, hr, test)
    p_h_log = h_m_log + h_r_log

    preds_final = {
        "mincer_v1": (np.exp(p_mv1_log) * s_mv1, p_mv1_log, mask_v1),
        "catboost_v5": (np.exp(p_v5_log) * s_v5_stored, p_v5_log, np.ones(len(test), bool)),
        "hibrido_v1": (np.exp(p_h_log) * s_h_stored, p_h_log, np.ones(len(test), bool)),
    }

    rows = []
    for k, (p, pl, mk) in preds_final.items():
        m = metrics(y[mk], p, y_log[mk], pl)
        var = float(np.var(y[mk]))
        m["checagem_rmse2_igual_(1-r2)var"] = float(abs(m["rmse"] ** 2 - (1 - m["r2"]) * var) / var)
        m["var_alvo_rs2"] = var
        r = _row(k, "teste", "procedimento_original", {"mincer_v1": s_mv1, "catboost_v5": s_v5_stored, "hibrido_v1": s_h_stored}[k], m)
        for met, ref in ARTIGO[k].items():
            r[f"artigo_{met}"] = ref
            r[f"dif_{met}"] = round(m[met] - ref, 4)
        rows.append(r)
    reproducao = pd.DataFrame(rows)
    reproducao.to_csv(RESULTS_DIR / "metricas_reproduzidas.csv", index=False)
    summary["reproducao"] = reproducao.to_dict("records")
    summary["mincer_v1_subconjunto"] = {
        "linhas_teste": int(len(test)),
        "linhas_avaliadas_mincer_v1": int(mask_v1.sum()),
        "pct": float(mask_v1.mean() * 100),
        "motivo": "evaluate_mincer_v1.py aplica dropna em possui_carteira_assinada (nula para não empregados).",
        "posicao_ocupacao_no_subconjunto": test.loc[mask_v1, "posicao_ocupacao"].astype(str).value_counts().to_dict(),
    }

    # ------------------------------------------------------------------
    # 2. Comparação pareada no subconjunto do Mincer V1 + componente estrutural
    # ------------------------------------------------------------------
    pair = []
    for k in ["catboost_v5", "hibrido_v1"]:
        p, pl, _ = preds_final[k]
        pair.append(_row(k, "teste_subconjunto_mincer_v1", "procedimento_original", None,
                         metrics(y[mask_v1], p[mask_v1], y_log[mask_v1], pl[mask_v1])))
    pair.append(_row("mincer_v1", "teste_subconjunto_mincer_v1", "procedimento_original", s_mv1,
                     metrics(y[mask_v1], preds_final["mincer_v1"][0], y_log[mask_v1], p_mv1_log)))
    # componente estrutural do híbrido sozinho (todas as linhas), com Duan dos seus resíduos de treino
    tr_m_log, tr_r_log = predict_hybrid_components(hm, hr, train)
    y_tr_log = np.log(train[TARGET].values)
    s_struct = duan_smearing(y_tr_log - tr_m_log)
    pair.append(_row("componente_mincer_do_hibrido", "teste", "smearing_duan_treino", s_struct,
                     metrics(y, np.exp(h_m_log) * s_struct, y_log, h_m_log)))
    pd.DataFrame(pair).to_csv(RESULTS_DIR / "comparacao_pareada_subconjunto.csv", index=False)
    summary["comparacao_pareada"] = pair

    # ------------------------------------------------------------------
    # 3. Sensibilidade ao fator de smearing
    # ------------------------------------------------------------------
    p_v5_tr = predict_v5_log(v5, train)
    p_v5_val = predict_v5_log(v5, val)
    y_val_log = np.log(val[TARGET].values)
    va_m_log, va_r_log = predict_hybrid_components(hm, hr, val)

    factors = {
        ("catboost_v5", "armazenado_no_artefato (1,0 = sem correção)"): s_v5_stored,
        ("catboost_v5", "duan_residuos_treino"): duan_smearing(y_tr_log - p_v5_tr),
        ("catboost_v5", "duan_residuos_validacao"): duan_smearing(y_val_log - p_v5_val),
        ("hibrido_v1", "armazenado_no_artefato (resíduos do estágio Mincer)"): s_h_stored,
        ("hibrido_v1", "recalculo_como_implementado (resíduos do estágio Mincer)"): duan_smearing(y_tr_log - tr_m_log),
        ("hibrido_v1", "duan_residuos_finais_treino"): duan_smearing(y_tr_log - (tr_m_log + tr_r_log)),
        ("hibrido_v1", "duan_residuos_finais_validacao"): duan_smearing(y_val_log - (va_m_log + va_r_log)),
        ("hibrido_v1", "sem_correcao"): 1.0,
    }
    sens = []
    for (k, var), s in factors.items():
        pl = p_v5_log if k == "catboost_v5" else p_h_log
        sens.append(_row(k, "teste", var, s, metrics(y, np.exp(pl) * s, y_log, pl)))
    # inversa coerente com log1p para o V5 (expm1)
    sens.append(_row("catboost_v5", "teste", "expm1_sem_correcao (inversa de log1p)", 1.0,
                     metrics(y, np.expm1(p_v5_log), y_log, p_v5_log)))
    sens_df = pd.DataFrame(sens)
    sens_df.to_csv(RESULTS_DIR / "sensibilidade_smearing.csv", index=False)
    summary["sensibilidade_smearing"] = sens_df.to_dict("records")

    # curva diagnóstica R² original x fator multiplicativo (não usada para seleção)
    grid = np.round(np.arange(0.90, 1.401, 0.01), 2)
    curve = []
    for s in grid:
        for k, pl in [("catboost_v5", p_v5_log), ("hibrido_v1", p_h_log)]:
            m = metrics(y, np.exp(pl) * s)
            curve.append({"modelo": k, "fator": s, "r2": m["r2"], "rmse": m["rmse"], "mae": m["mae"]})
    pd.DataFrame(curve).to_csv(RESULTS_DIR / "curva_r2_vs_fator_smearing.csv", index=False)

    # ------------------------------------------------------------------
    # 4. Baselines ingênuas (estatísticas do treino aplicadas ao teste)
    # ------------------------------------------------------------------
    y_tr = train[TARGET].values
    base = []
    for nome, c in [("media_treino", float(np.mean(y_tr))), ("mediana_treino", float(np.median(y_tr)))]:
        pc = np.full_like(y, c, dtype=float)
        m = metrics(y, pc, y_log, np.log(pc))
        base.append(_row(f"baseline_{nome}", "teste", f"constante = R$ {c:,.2f}", None, m))
    pc = np.full_like(y, float(np.mean(y_tr_log)))
    base.append(_row("baseline_media_log_treino", "teste", f"exp(média de log) = R$ {np.exp(np.mean(y_tr_log)):,.2f}", None,
                     metrics(y, np.exp(pc), y_log, pc)))
    for k, (p, pl, mk) in preds_final.items():
        if k != "mincer_v1":
            base.append(_row(k, "teste", "procedimento_original", None, metrics(y, p, y_log, pl)))
    base_df = pd.DataFrame(base)
    base_df.to_csv(RESULTS_DIR / "baselines.csv", index=False)
    summary["baselines"] = base_df.to_dict("records")

    # ------------------------------------------------------------------
    # 5. Resíduos (configuração reportada no artigo)
    # ------------------------------------------------------------------
    res = []
    for k, (p, pl, mk) in preds_final.items():
        res.append(residual_summary(k, y[mk], p, y_log[mk], pl))
    res_df = pd.DataFrame(res)
    res_df.to_csv(RESULTS_DIR / "residuos_resumo.csv", index=False)
    summary["residuos"] = res

    # ------------------------------------------------------------------
    # 6. Desempenho por faixa de renda observada (quintis e decis do teste)
    # ------------------------------------------------------------------
    pf = {MODEL_LABELS[k]: preds_final[k][0] for k in ["catboost_v5", "hibrido_v1"]}
    # Mincer V1 apenas no seu subconjunto: tabela separada para não misturar populações
    q5 = band_table(y, pf, 5, "quintis_teste_completo")
    q10 = band_table(y, pf, 10, "decis_teste_completo")
    sub = {MODEL_LABELS[k]: preds_final[k][0][mask_v1] for k in ["catboost_v5", "hibrido_v1"]}
    sub[MODEL_LABELS["mincer_v1"]] = preds_final["mincer_v1"][0]
    q5s = band_table(y[mask_v1], sub, 5, "quintis_subconjunto_mincer_v1")
    bands = pd.concat([q5, q10, q5s], ignore_index=True)
    bands.to_csv(RESULTS_DIR / "desempenho_por_faixa_renda.csv", index=False)

    # versão com smearing de Duan corrigido para o híbrido e aplicado ao V5 (sensibilidade)
    s_v5_duan = factors[("catboost_v5", "duan_residuos_treino")]
    s_h_duan = factors[("hibrido_v1", "duan_residuos_finais_treino")]
    pf_corr = {
        MODEL_LABELS["catboost_v5"] + " (Duan treino)": np.exp(p_v5_log) * s_v5_duan,
        MODEL_LABELS["hibrido_v1"] + " (Duan treino)": np.exp(p_h_log) * s_h_duan,
    }
    band_table(y, pf_corr, 5, "quintis_teste_completo_smearing_duan").to_csv(
        RESULTS_DIR / "desempenho_por_faixa_renda_smearing_duan.csv", index=False)

    # ------------------------------------------------------------------
    # 7. Desempenho por ano da pesquisa (recuperado do id_domicilio)
    # ------------------------------------------------------------------
    yr = survey_year(test).values
    per_year = []
    for a in sorted(np.unique(yr)):
        sel = yr == a
        for k in ["catboost_v5", "hibrido_v1"]:
            p, pl, _ = preds_final[k]
            m = metrics(y[sel], p[sel], y_log[sel], pl[sel])
            m.update(ano=int(a), modelo=k, residuo_log_medio=float(np.mean(y_log[sel] - pl[sel])),
                     renda_media_observada=float(y[sel].mean()), renda_media_prevista=float(p[sel].mean()))
            per_year.append(m)
    pd.DataFrame(per_year).to_csv(RESULTS_DIR / "desempenho_por_ano.csv", index=False)

    # Quanto da variância do log da renda é explicada pelo ano (análise exploratória, OLS simples)
    yr_tr = survey_year(train).astype(str).to_frame()
    yr_te = survey_year(test).astype(str).to_frame()
    ohe = OneHotEncoder(handle_unknown="ignore").fit(yr_tr)
    lr_year = LinearRegression().fit(ohe.transform(yr_tr), y_tr_log)
    r2_year_only = float(1 - np.sum((y_log - lr_year.predict(ohe.transform(yr_te))) ** 2) / np.sum((y_log - y_log.mean()) ** 2))
    # componente Mincer estendido do híbrido + dummies de ano (mesmas variáveis, reestimado)
    cols = ["anos_estudo", "experiencia_aprox", "idade_quadrado", "sexo", "regiao", "possui_carteira_assinada"]
    Xtr_m, _ = prepare_hybrid_frames(train)
    Xte_m, _ = prepare_hybrid_frames(test)
    Xtr_y = Xtr_m.assign(ano=survey_year(train).astype(str).values)
    Xte_y = Xte_m.assign(ano=survey_year(test).astype(str).values)
    pipe = Pipeline([
        ("pre", ColumnTransformer([
            ("num", "passthrough", ["anos_estudo", "experiencia_aprox", "idade_quadrado"]),
            ("cat", OneHotEncoder(drop="first", handle_unknown="ignore"), ["sexo", "regiao", "possui_carteira_assinada", "ano"]),
        ])),
        ("reg", LinearRegression()),
    ])
    Xtr_y = Xtr_y.fillna({"anos_estudo": 8, "experiencia_aprox": 21, "idade_quadrado": 1225})
    Xte_y = Xte_y.fillna({"anos_estudo": 8, "experiencia_aprox": 21, "idade_quadrado": 1225})
    for c in ["sexo", "regiao", "possui_carteira_assinada"]:
        Xtr_y[c] = Xtr_y[c].astype(str)
        Xte_y[c] = Xte_y[c].astype(str)
    pipe.fit(Xtr_y, y_tr_log)
    r2_m_year = float(1 - np.sum((y_log - pipe.predict(Xte_y)) ** 2) / np.sum((y_log - y_log.mean()) ** 2))
    summary["informacao_temporal"] = {
        "r2_log_teste_somente_dummies_de_ano": r2_year_only,
        "r2_log_teste_componente_mincer_do_hibrido": float(metrics(y, np.exp(h_m_log), y_log, h_m_log)["r2_log"]),
        "r2_log_teste_mincer_estendido_mais_dummies_de_ano": r2_m_year,
        "observacao": "Análise exploratória: o ano não é atributo de nenhum modelo final; não substitui os modelos.",
    }

    # ------------------------------------------------------------------
    # 8. Importância das variáveis
    # ------------------------------------------------------------------
    v5_model = v5["model"]
    Xv5_val = prepare_v5_features(v5, val)
    pool_v5 = Pool(Xv5_val, label=np.log1p(val[TARGET].values), cat_features=v5["cat_features"])
    _, Xh_val = prepare_hybrid_frames(val)
    Xh_val = Xh_val[hr.feature_names_]
    h_cats = [hr.feature_names_[i] for i in hr.get_cat_feature_indices()]
    pool_h = Pool(Xh_val, label=y_val_log - va_m_log, cat_features=h_cats)
    rng = np.random.default_rng(42)
    idx = rng.choice(len(val), size=5000, replace=False)
    imp_rows = []
    for nome, model, pool, Xp in [("catboost_v5", v5_model, pool_v5, Xv5_val), ("catboost_residual_hibrido", hr, pool_h, Xh_val)]:
        pvc = model.get_feature_importance(type="PredictionValuesChange")
        lfc = model.get_feature_importance(data=pool, type="LossFunctionChange")
        shap_pool = Pool(Xp.iloc[idx], cat_features=[model.feature_names_[i] for i in model.get_cat_feature_indices()])
        shap = model.get_feature_importance(data=shap_pool, type="ShapValues")[:, :-1]
        mean_abs = np.abs(shap).mean(axis=0)
        for f, a, b, c in zip(model.feature_names_, pvc, lfc, mean_abs):
            imp_rows.append({"modelo": nome, "atributo": f, "prediction_values_change_pct": float(a),
                             "loss_function_change_validacao": float(b), "shap_media_abs_validacao_5000": float(c)})
    imp = pd.DataFrame(imp_rows)
    imp["rank_pvc"] = imp.groupby("modelo")["prediction_values_change_pct"].rank(ascending=False).astype(int)
    imp = imp.sort_values(["modelo", "rank_pvc"])
    imp.to_csv(RESULTS_DIR / "importancia_variaveis.csv", index=False)

    # coeficientes dos componentes lineares
    coef_rows = []
    for nome, pipe_ in [("mincer_v1", mv1), ("componente_mincer_do_hibrido", hm)]:
        names = pipe_.named_steps["preprocess"].get_feature_names_out()
        reg = pipe_.named_steps["regressor"]
        coef_rows += [{"modelo": nome, "termo": n, "coeficiente": float(c)} for n, c in zip(names, reg.coef_)]
        coef_rows.append({"modelo": nome, "termo": "intercepto", "coeficiente": float(reg.intercept_)})
    pd.DataFrame(coef_rows).to_csv(RESULTS_DIR / "coeficientes_lineares.csv", index=False)

    # ------------------------------------------------------------------
    # 9. Intervalos de incerteza (fórmula da API) e cobertura empírica
    # ------------------------------------------------------------------
    res_val = y_val_log - (va_m_log + va_r_log)
    sigma_val = float(np.std(res_val))
    sigma_test = float(np.std(y_log - p_h_log))
    q_lo, q_hi = np.quantile(res_val, [0.025, 0.975])
    variants = {
        "API (sigma=0,5737; bounds x smearing 1,2539)": (p_h_log - API_Z * API_SIGMA_LOG, p_h_log + API_Z * API_SIGMA_LOG, s_h_stored),
        "log-normal sem smearing nos limites (sigma=0,5737)": (p_h_log - API_Z * API_SIGMA_LOG, p_h_log + API_Z * API_SIGMA_LOG, 1.0),
        "log-normal sem smearing, sigma da validação": (p_h_log - API_Z * sigma_val, p_h_log + API_Z * sigma_val, 1.0),
        "quantis empíricos 2,5%-97,5% dos resíduos de validação (split conformal)": (p_h_log + q_lo, p_h_log + q_hi, 1.0),
    }
    cov_rows = []
    pred_q = pd.qcut(np.exp(p_h_log) * s_h_stored, 5, labels=False)
    for nome, (lo, hi, s) in variants.items():
        lo_rs, hi_rs = np.exp(lo) * s, np.exp(hi) * s
        inside = (y >= lo_rs) & (y <= hi_rs)
        row = {"variante": nome, "cobertura_teste_pct": float(inside.mean() * 100),
               "abaixo_do_minimo_pct": float((y < lo_rs).mean() * 100), "acima_do_maximo_pct": float((y > hi_rs).mean() * 100),
               "largura_mediana_rs": float(np.median(hi_rs - lo_rs)), "largura_media_rs": float(np.mean(hi_rs - lo_rs))}
        for qq in range(5):
            row[f"cobertura_quintil_previsto_{qq + 1}_pct"] = float(inside[pred_q == qq].mean() * 100)
        cov_rows.append(row)
    pd.DataFrame(cov_rows).to_csv(RESULTS_DIR / "cobertura_intervalos.csv", index=False)
    summary["intervalos"] = {"sigma_api": API_SIGMA_LOG, "sigma_residuos_teste": sigma_test, "sigma_residuos_validacao": sigma_val,
                             "quantis_residuos_validacao": [float(q_lo), float(q_hi)], "variantes": cov_rows,
                             "origem_sigma_api": "ml_pipeline/src/models/prediction_interval_hybrid.py calcula np.std dos resíduos no TESTE"}

    # ------------------------------------------------------------------
    # 10. Sensibilidade à sobreposição de domicílios treino/teste
    # ------------------------------------------------------------------
    overlap = test["id_domicilio"].astype(str).isin(set(train["id_domicilio"].astype(str))).values
    ov = []
    for k in ["catboost_v5", "hibrido_v1"]:
        p, pl, _ = preds_final[k]
        for nome, sel in [("teste_completo", np.ones_like(overlap)), ("sem_domicilios_do_treino", ~overlap), ("apenas_domicilios_do_treino", overlap)]:
            ov.append(_row(k, nome, "procedimento_original", None, metrics(y[sel], p[sel], y_log[sel], pl[sel])))
    pd.DataFrame(ov).to_csv(RESULTS_DIR / "sensibilidade_sobreposicao_domicilios.csv", index=False)
    summary["sobreposicao_domicilios"] = ov

    # ------------------------------------------------------------------
    # 11. Modelo V6 (suplementar; não faz parte da comparação final)
    # ------------------------------------------------------------------
    try:
        import joblib
        v6 = joblib.load(MODELS / "catboost_v6_global.joblib")
        p6 = predict_v5_log(v6, test)
        summary["catboost_v6_suplementar"] = {
            "n_atributos": len(v6["model"].feature_names_), "arvores": int(v6["model"].tree_count_),
            "smearing_armazenado": float(v6["smearing_factor"]),
            **metrics(y, np.exp(p6) * float(v6["smearing_factor"]), y_log, p6),
        }
    except Exception as exc:  # pragma: no cover
        summary["catboost_v6_suplementar"] = {"erro": str(exc)}

    # ------------------------------------------------------------------
    # 12. Persistência das previsões do teste (para os gráficos)
    # ------------------------------------------------------------------
    out = pd.DataFrame({
        "ano_pesquisa": yr,
        "renda_observada": y,
        "pred_catboost_v5": preds_final["catboost_v5"][0],
        "pred_log_catboost_v5": p_v5_log,
        "pred_hibrido_v1": preds_final["hibrido_v1"][0],
        "pred_log_hibrido_v1": p_h_log,
        "pred_log_componente_mincer_hibrido": h_m_log,
        "pred_mincer_v1": np.nan,
        "pred_log_mincer_v1": np.nan,
        "no_subconjunto_mincer_v1": mask_v1,
        "domicilio_tambem_no_treino": overlap,
    })
    out.loc[mask_v1, "pred_mincer_v1"] = preds_final["mincer_v1"][0]
    out.loc[mask_v1, "pred_log_mincer_v1"] = p_mv1_log
    out.to_parquet(RESULTS_DIR / "previsoes_teste.parquet", index=False)

    summary["fatores_smearing"] = {f"{k}|{v}": s for (k, v), s in factors.items()}
    write_json(summary, RESULTS_DIR / "avaliacao_complementar.json")

    pd.set_option("display.width", 200)
    print(reproducao[["modelo", "n", "r2_log", "r2", "rmse", "mae", "dif_r2_log", "dif_r2", "dif_rmse", "dif_mae"]].round(4).to_string())
    print(sens_df[["modelo", "variante", "smearing", "r2", "rmse", "mae"]].round(4).to_string())
    print(base_df[["modelo", "variante", "r2_log", "r2", "rmse", "mae"]].round(4).to_string())
    print(pd.DataFrame(pair)[["modelo", "conjunto", "n", "r2_log", "r2", "rmse", "mae"]].round(4).to_string())
    print(pd.DataFrame(cov_rows).round(2).to_string())
    print(summary["informacao_temporal"])
    print(summary["catboost_v6_suplementar"])


if __name__ == "__main__":
    main()
