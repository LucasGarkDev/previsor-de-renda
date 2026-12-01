"""Validação cruzada complementar (5 folds) sobre data/processed/v3/train.parquet.

Executa dois protocolos e grava métricas por fold em escala log e em escala monetária:

Protocolo A - "replicação": reproduz exatamente os scripts originais
    ml_pipeline/src/models/cross_validate_catboost.py e cross_validate_hybrid.py
    (KFold embaralhado, seed 42; id_domicilio presente como atributo categórico;
    CatBoost 1000 iterações, lr 0.05, depth 8; imputação pela mediana antes dos folds).
    Objetivo: conferir os valores reportados (0,5816 ± 0,0047 e 0,5807 ± 0,0051)
    e acrescentar as métricas na escala original.

Protocolo B - "corrigido": mesma especificação dos modelos finais
    - GroupKFold por id_domicilio (nenhum domicílio aparece em treino e validação do mesmo fold);
    - id_domicilio excluído dos atributos;
    - CatBoost V5: 16 atributos, alvo log1p, 1982 iterações (= nº de árvores do artefato final),
      lr 0.03, depth 8, seed 42, NaN numérico -> -999 (como no treino original);
    - Híbrido V1: Mincer estendido (anos_estudo, experiencia_aprox, idade_quadrado, sexo,
      regiao, carteira) + CatBoost residual (22 atributos, 1000 iterações, lr 0.05, depth 8);
    - Mincer V1: OLS com experiência e experiência² nas linhas com carteira definida.
    Fatores de smearing estimados apenas na parte de treino de cada fold.

Uso (a partir de tcc-previsor-renda/):
    python -m ml_pipeline.src.validacao.validacao_cruzada_complementar [--protocolos A B]
"""

from __future__ import annotations

import argparse
import time

import numpy as np
import pandas as pd
from catboost import CatBoostRegressor
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GroupKFold, KFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from ml_pipeline.src.validacao.comum import (
    MINCER_V1_FEATURES,
    MINCER_V1_REQUIRED,
    RESULTS_DIR,
    TARGET,
    add_mincer_v1_features,
    duan_smearing,
    ensure_dirs,
    load_catboost_v5,
    load_split,
    metrics,
)

SEED = 42
N_FOLDS = 5


def _hybrid_mincer_pipeline() -> Pipeline:
    numeric = ["anos_estudo", "experiencia_aprox", "idade_quadrado"]
    categorical = ["sexo", "regiao", "possui_carteira_assinada"]
    pre = ColumnTransformer(
        transformers=[
            ("num", Pipeline([("imputer", SimpleImputer(strategy="median"))]), numeric),
            (
                "cat",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("onehot", OneHotEncoder(drop="first", handle_unknown="ignore")),
                    ]
                ),
                categorical,
            ),
        ]
    )
    return Pipeline([("preprocess", pre), ("regressor", LinearRegression())])


def _mincer_v1_pipeline() -> Pipeline:
    pre = ColumnTransformer(
        transformers=[("cat", OneHotEncoder(handle_unknown="ignore"), ["sexo", "possui_carteira_assinada", "regiao"])],
        remainder="passthrough",
    )
    return Pipeline([("preprocess", pre), ("regressor", LinearRegression())])


def _record(rows, protocolo, modelo, fold, y, y_log, pred_log, smearing, variante=""):
    pred = np.exp(pred_log) * smearing
    m = metrics(y, pred, y_log, pred_log)
    m.update(protocolo=protocolo, modelo=modelo, variante=variante, fold=fold, smearing=smearing)
    rows.append(m)
    print(
        f"  [{protocolo}] {modelo}{(' / ' + variante) if variante else ''} fold {fold}: "
        f"R2log={m['r2_log']:.4f} R2={m['r2']:.4f} RMSE={m['rmse']:.2f} MAE={m['mae']:.2f} (s={smearing:.4f})",
        flush=True,
    )


# ----------------------------------------------------------------------
# Protocolo A — replicação fiel dos scripts originais
# ----------------------------------------------------------------------
def protocolo_a(df: pd.DataFrame, rows: list) -> None:
    print("\n=== Protocolo A (replicação dos scripts originais) ===", flush=True)
    X = df.drop(columns=[TARGET]).copy()  # id_domicilio permanece, como no original
    y = df[TARGET].values
    y_log = np.log(df[TARGET]).values
    cat_features = X.select_dtypes(include=["object", "category"]).columns.tolist()
    for col in cat_features:
        X[col] = X[col].astype(str).fillna("missing")
    numeric_cols = X.select_dtypes(include=["int64", "float64"]).columns.tolist()
    for col in numeric_cols:
        X[col] = X[col].fillna(X[col].median())

    kf = KFold(n_splits=N_FOLDS, shuffle=True, random_state=SEED)
    for fold, (tr, va) in enumerate(kf.split(X), start=1):
        t0 = time.time()
        Xtr, Xva = X.iloc[tr], X.iloc[va]
        # CatBoost (cross_validate_catboost.py)
        cb = CatBoostRegressor(iterations=1000, depth=8, learning_rate=0.05, loss_function="RMSE",
                               verbose=False, random_seed=SEED, allow_writing_files=False)
        cb.fit(Xtr, y_log[tr], cat_features=cat_features)
        p_va = cb.predict(Xva)
        s_in = duan_smearing(y_log[tr] - cb.predict(Xtr))
        _record(rows, "A", "catboost_cv_original", fold, y[va], y_log[va], p_va, 1.0, "sem_smearing")
        _record(rows, "A", "catboost_cv_original", fold, y[va], y_log[va], p_va, s_in, "smearing_duan_treino")

        # Híbrido (cross_validate_hybrid.py)
        mincer = _hybrid_mincer_pipeline()
        mincer.fit(Xtr, y_log[tr])
        m_tr, m_va = mincer.predict(Xtr), mincer.predict(Xva)
        res_tr = y_log[tr] - m_tr
        rc = CatBoostRegressor(iterations=1000, depth=8, learning_rate=0.05, loss_function="RMSE",
                               verbose=False, random_seed=SEED, allow_writing_files=False)
        rc.fit(Xtr, res_tr, cat_features=cat_features)
        p_va_h = m_va + rc.predict(Xva)
        s_impl = duan_smearing(res_tr)  # como implementado em train_hybrid_v1.py
        s_corr = duan_smearing(y_log[tr] - (m_tr + rc.predict(Xtr)))
        _record(rows, "A", "hibrido_cv_original", fold, y[va], y_log[va], p_va_h, 1.0, "sem_smearing")
        _record(rows, "A", "hibrido_cv_original", fold, y[va], y_log[va], p_va_h, s_impl, "smearing_como_implementado")
        _record(rows, "A", "hibrido_cv_original", fold, y[va], y_log[va], p_va_h, s_corr, "smearing_duan_final")
        print(f"  fold {fold} concluído em {time.time() - t0:.0f}s", flush=True)


# ----------------------------------------------------------------------
# Protocolo B — corrigido (GroupKFold por domicílio, especificação final)
# ----------------------------------------------------------------------
def protocolo_b(df: pd.DataFrame, rows: list) -> None:
    print("\n=== Protocolo B (GroupKFold por domicílio, especificação final) ===", flush=True)
    bundle = load_catboost_v5()
    v5_features = list(bundle["model"].feature_names_)
    v5_cats = list(bundle["cat_features"])

    y = df[TARGET].values
    y_log = np.log(df[TARGET]).values
    groups = df["id_domicilio"].astype(str).values

    # CatBoost V5 (mesmo pré-processamento de train_catboost_v5_global.py)
    Xv5 = df[v5_features].copy()
    for col in v5_cats:
        Xv5[col] = Xv5[col].astype(str).fillna("NA")
    Xv5 = Xv5.fillna(-999)

    # Híbrido V1 (mesmo pré-processamento de train_hybrid_v1.py)
    dh = df.copy()
    for col in ["anos_estudo", "experiencia_aprox", "idade_quadrado"]:
        dh[col] = pd.to_numeric(dh[col], errors="coerce")
    Xh_mincer = dh[["anos_estudo", "experiencia_aprox", "idade_quadrado", "sexo", "regiao", "possui_carteira_assinada"]]
    Xh_cat = dh.drop(columns=[TARGET, "id_domicilio"]).copy()
    h_cats = Xh_cat.select_dtypes(include=["object", "category"]).columns.tolist()
    for col in h_cats:
        Xh_cat[col] = Xh_cat[col].astype(str).fillna("MISSING")

    # Mincer V1 (subconjunto com carteira definida, como em train_mincer_v1.py)
    mask_v1 = ((df[TARGET] > 0) & df[MINCER_V1_REQUIRED].notna().all(axis=1)).values
    dv1 = df[MINCER_V1_REQUIRED].copy()
    dv1 = dv1.astype({"anos_estudo": float, "idade": float}, errors="ignore")
    dv1 = add_mincer_v1_features(dv1)

    gkf = GroupKFold(n_splits=N_FOLDS, shuffle=True, random_state=SEED)
    for fold, (tr, va) in enumerate(gkf.split(Xv5, y_log, groups), start=1):
        t0 = time.time()
        assert not set(groups[tr]) & set(groups[va]), "domicílio compartilhado entre treino e validação"

        # --- CatBoost V5
        cb = CatBoostRegressor(iterations=1982, depth=8, learning_rate=0.03, loss_function="RMSE",
                               eval_metric="RMSE", random_seed=SEED, verbose=False, allow_writing_files=False)
        cb.fit(Xv5.iloc[tr], np.log1p(y[tr]), cat_features=v5_cats)
        p_tr, p_va = cb.predict(Xv5.iloc[tr]), cb.predict(Xv5.iloc[va])
        s_v5 = duan_smearing(y_log[tr] - p_tr)
        _record(rows, "B", "catboost_v5", fold, y[va], y_log[va], p_va, 1.0, "sem_smearing")
        _record(rows, "B", "catboost_v5", fold, y[va], y_log[va], p_va, s_v5, "smearing_duan_treino")

        # --- Híbrido V1
        mincer = _hybrid_mincer_pipeline()
        mincer.fit(Xh_mincer.iloc[tr], y_log[tr])
        m_tr, m_va = mincer.predict(Xh_mincer.iloc[tr]), mincer.predict(Xh_mincer.iloc[va])
        res_tr = y_log[tr] - m_tr
        rc = CatBoostRegressor(iterations=1000, depth=8, learning_rate=0.05, loss_function="RMSE",
                               random_seed=SEED, verbose=False, allow_writing_files=False)
        rc.fit(Xh_cat.iloc[tr], res_tr, cat_features=h_cats)
        r_tr, r_va = rc.predict(Xh_cat.iloc[tr]), rc.predict(Xh_cat.iloc[va])
        s_impl = duan_smearing(res_tr)
        s_corr = duan_smearing(y_log[tr] - (m_tr + r_tr))
        p_h = m_va + r_va
        _record(rows, "B", "hibrido_v1", fold, y[va], y_log[va], p_h, 1.0, "sem_smearing")
        _record(rows, "B", "hibrido_v1", fold, y[va], y_log[va], p_h, s_impl, "smearing_como_implementado")
        _record(rows, "B", "hibrido_v1", fold, y[va], y_log[va], p_h, s_corr, "smearing_duan_final")
        # componente estrutural isolado (Mincer estendido), todas as linhas
        _record(rows, "B", "componente_mincer_do_hibrido", fold, y[va], y_log[va], m_va, s_impl, "smearing_duan_treino")

        # --- Mincer V1 (apenas linhas com carteira definida)
        tr1, va1 = tr[mask_v1[tr]], va[mask_v1[va]]
        mv1 = _mincer_v1_pipeline()
        mv1.fit(dv1.iloc[tr1][MINCER_V1_FEATURES], y_log[tr1])
        s_v1 = duan_smearing(y_log[tr1] - mv1.predict(dv1.iloc[tr1][MINCER_V1_FEATURES]))
        p_v1 = mv1.predict(dv1.iloc[va1][MINCER_V1_FEATURES])
        _record(rows, "B", "mincer_v1_subconjunto_carteira", fold, y[va1], y_log[va1], p_v1, s_v1, "smearing_duan_treino")
        # V5 e híbrido no mesmo subconjunto do Mincer V1 (comparação pareada)
        sel = mask_v1[va]
        _record(rows, "B", "catboost_v5_subconjunto_carteira", fold, y[va][sel], y_log[va][sel], p_va[sel], s_v5, "smearing_duan_treino")
        _record(rows, "B", "hibrido_v1_subconjunto_carteira", fold, y[va][sel], y_log[va][sel], p_h[sel], s_corr, "smearing_duan_final")
        print(f"  fold {fold} concluído em {time.time() - t0:.0f}s", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocolos", nargs="+", default=["A", "B"], choices=["A", "B"])
    args = parser.parse_args()

    ensure_dirs()
    df = load_split("train").reset_index(drop=True)
    print(f"Base de treino v3: {len(df)} linhas", flush=True)

    rows: list = []
    t0 = time.time()
    if "A" in args.protocolos:
        protocolo_a(df, rows)
        pd.DataFrame(rows).to_csv(RESULTS_DIR / "cv_folds.csv", index=False)
    if "B" in args.protocolos:
        protocolo_b(df, rows)

    folds = pd.DataFrame(rows)
    cols = ["protocolo", "modelo", "variante", "fold", "n", "smearing", "r2_log", "rmse_log", "mae_log", "r2", "rmse", "mae"]
    folds = folds[cols]
    folds.to_csv(RESULTS_DIR / "cv_folds.csv", index=False)

    summary = (
        folds.groupby(["protocolo", "modelo", "variante"], sort=False)[["r2_log", "rmse_log", "mae_log", "r2", "rmse", "mae", "smearing"]]
        .agg(["mean", "std"])
    )
    # desvio padrão populacional (np.std, ddof=0) para comparabilidade com os scripts originais
    pop_std = folds.groupby(["protocolo", "modelo", "variante"], sort=False)[["r2_log", "r2", "rmse", "mae"]].agg(lambda s: float(np.std(s)))
    summary.columns = [f"{a}_{b}" for a, b in summary.columns]
    for c in pop_std.columns:
        summary[f"{c}_std_pop"] = pop_std[c]
    summary.reset_index().to_csv(RESULTS_DIR / "cv_resumo.csv", index=False)
    print(f"\nConcluído em {(time.time() - t0) / 60:.1f} min")
    print(summary.round(4).to_string())


if __name__ == "__main__":
    main()
