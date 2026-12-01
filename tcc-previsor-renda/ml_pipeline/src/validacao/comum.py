"""Funções compartilhadas pela auditoria científica.

As funções de predição reproduzem fielmente os scripts de avaliação originais:

- Mincer V1 ............ ml_pipeline/src/models/evaluate_mincer_v1.py
- CatBoost V5 Global ... ml_pipeline/src/models/evaluate_catboost_v5_proper.py
- Híbrido V1 ........... ml_pipeline/src/models/evaluate_hybrid_v1.py

Nenhuma função aqui altera os artefatos persistidos.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

ROOT = Path(__file__).resolve().parents[3]
DATA_V3 = ROOT / "data" / "processed" / "v3"
MODELS = ROOT / "models"
ARTIFACTS = ROOT / "artifacts"
OUT_DIR = ROOT / "docs" / "validacao_cientifica"
RESULTS_DIR = OUT_DIR / "resultados"
CHARTS_DIR = OUT_DIR / "graficos"

TARGET = "renda_mensal_ocupacao_principal_deflacionado"

MINCER_V1_REQUIRED = [
    "anos_estudo",
    "idade",
    "sexo",
    "possui_carteira_assinada",
    "regiao",
    TARGET,
]
MINCER_V1_FEATURES = [
    "anos_estudo",
    "experiencia",
    "experiencia_squared",
    "sexo",
    "possui_carteira_assinada",
    "regiao",
]
HYBRID_MINCER_FEATURES = [
    "anos_estudo",
    "experiencia_aprox",
    "idade_quadrado",
    "sexo",
    "regiao",
    "possui_carteira_assinada",
]

# Códigos IBGE de UF usados no prefixo de id_domicilio.
UF_CODE = {
    "RO": 11, "AC": 12, "AM": 13, "RR": 14, "PA": 15, "AP": 16, "TO": 17,
    "MA": 21, "PI": 22, "CE": 23, "RN": 24, "PB": 25, "PE": 26, "AL": 27,
    "SE": 28, "BA": 29, "MG": 31, "ES": 32, "RJ": 33, "SP": 35, "PR": 41,
    "SC": 42, "RS": 43, "MS": 50, "MT": 51, "GO": 52, "DF": 53,
}

MODEL_LABELS = {
    "mincer_v1": "Mincer V1",
    "catboost_v5": "CatBoost V5",
    "hibrido_v1": "Híbrido V1",
}


# ----------------------------------------------------------------------
# I/O
# ----------------------------------------------------------------------
def ensure_dirs() -> None:
    for d in (OUT_DIR, RESULTS_DIR, CHARTS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def load_split(name: str) -> pd.DataFrame:
    return pd.read_parquet(DATA_V3 / f"{name}.parquet")


def file_hashes(path: Path) -> dict:
    data = path.read_bytes()
    return {
        "md5_arquivo": hashlib.md5(data).hexdigest(),
        "sha256_arquivo": hashlib.sha256(data).hexdigest(),
        "tamanho_bytes": len(data),
    }


def content_hash(df: pd.DataFrame) -> str:
    """Mesmo procedimento de ml_pipeline/src/debug/check_dataset_signature.py."""
    return hashlib.md5(pd.util.hash_pandas_object(df, index=True).values).hexdigest()


def write_json(obj, path: Path) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=_json_default) + "\n", encoding="utf-8")


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, Path):
        return str(o.relative_to(ROOT)) if o.is_absolute() else str(o)
    return str(o)


# ----------------------------------------------------------------------
# Ano da pesquisa recuperado do id_domicilio
# ----------------------------------------------------------------------
def survey_year(df: pd.DataFrame) -> pd.Series:
    """Recupera o ano da PNAD a partir do prefixo de ``id_domicilio``.

    Formato observado: 15 dígitos -> AAAA + UF(2) + ...; 13 dígitos -> AA + UF(2) + ...
    A validação (UF do prefixo x sigla_uf) é feita em auditoria_dados.py.
    """
    ids = df["id_domicilio"].astype(str)
    length = ids.str.len()
    year = np.where(length == 15, ids.str[:4].astype(int), 1900 + ids.str[:2].astype(int))
    return pd.Series(year, index=df.index, name="ano_pesquisa")


def uf_code_from_id(df: pd.DataFrame) -> pd.Series:
    ids = df["id_domicilio"].astype(str)
    length = ids.str.len()
    code = np.where(length == 15, ids.str[4:6].astype(int), ids.str[2:4].astype(int))
    return pd.Series(code, index=df.index, name="uf_codigo_id")


# ----------------------------------------------------------------------
# Métricas
# ----------------------------------------------------------------------
def metrics(y_true, y_pred, y_true_log=None, y_pred_log=None) -> dict:
    out = {}
    if y_true_log is not None:
        out["r2_log"] = r2_score(y_true_log, y_pred_log)
        out["rmse_log"] = float(np.sqrt(mean_squared_error(y_true_log, y_pred_log)))
        out["mae_log"] = mean_absolute_error(y_true_log, y_pred_log)
    out["r2"] = r2_score(y_true, y_pred)
    out["rmse"] = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    out["mae"] = mean_absolute_error(y_true, y_pred)
    out["n"] = int(len(y_true))
    return out


def duan_smearing(log_residuals) -> float:
    return float(np.mean(np.exp(np.asarray(log_residuals, dtype=float))))


# ----------------------------------------------------------------------
# Modelos (carregamento + predição em escala log, fiel aos scripts originais)
# ----------------------------------------------------------------------
def add_mincer_v1_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["experiencia"] = (df["idade"] - df["anos_estudo"] - 6).clip(lower=0)
    df["experiencia_squared"] = df["experiencia"] ** 2
    return df


def load_mincer_v1():
    model = joblib.load(ARTIFACTS / "mincer_v1" / "model.joblib")
    smearing = float(joblib.load(ARTIFACTS / "mincer_v1" / "smearing.joblib"))
    return model, smearing


def mincer_v1_subset_mask(df: pd.DataFrame) -> pd.Series:
    """Linhas avaliáveis pelo script original (renda > 0 e dropna nas colunas exigidas)."""
    return (df[TARGET] > 0) & df[MINCER_V1_REQUIRED].notna().all(axis=1)


def predict_mincer_v1_log(model, df: pd.DataFrame) -> np.ndarray:
    d = df[MINCER_V1_REQUIRED].copy()
    d["anos_estudo"] = d["anos_estudo"].astype(float)
    d["idade"] = d["idade"].astype(float)
    d = add_mincer_v1_features(d)
    return model.predict(d[MINCER_V1_FEATURES])


def load_catboost_v5():
    bundle = joblib.load(MODELS / "catboost_v5_global.joblib")
    return bundle


def prepare_v5_features(bundle, df: pd.DataFrame) -> pd.DataFrame:
    model = bundle["model"]
    X = df[model.feature_names_].copy()
    for col in bundle["cat_features"]:
        if col in X.columns:
            X[col] = X[col].astype(str)
    return X


def predict_v5_log(bundle, df: pd.DataFrame) -> np.ndarray:
    """O modelo foi treinado em log1p(y); a avaliação original trata a saída como log(y)."""
    return bundle["model"].predict(prepare_v5_features(bundle, df))


def load_hybrid():
    mincer = joblib.load(MODELS / "mincer_hybrid_v1.pkl")
    residual = CatBoostRegressor()
    residual.load_model(str(MODELS / "catboost_residual_v1.cbm"))
    smearing = float(joblib.load(MODELS / "smearing_hybrid_v1.pkl"))
    return mincer, residual, smearing


def prepare_hybrid_frames(df: pd.DataFrame):
    d = df.copy()
    for col in ["anos_estudo", "experiencia_aprox", "idade_quadrado", TARGET]:
        d[col] = pd.to_numeric(d[col], errors="coerce")
    X_mincer = d[["anos_estudo", "experiencia_aprox", "idade_quadrado", "sexo", "regiao", "possui_carteira_assinada"]]
    X_cat = d.drop(columns=[TARGET, "id_domicilio"]).copy()
    cat_cols = X_cat.select_dtypes(include=["object", "category"]).columns.tolist()
    for col in cat_cols:
        X_cat[col] = X_cat[col].astype(str).fillna("MISSING")
    return X_mincer, X_cat


def predict_hybrid_components(mincer, residual, df: pd.DataFrame):
    X_mincer, X_cat = prepare_hybrid_frames(df)
    mincer_log = mincer.predict(X_mincer)
    residual_log = residual.predict(X_cat[residual.feature_names_])
    return mincer_log, residual_log
