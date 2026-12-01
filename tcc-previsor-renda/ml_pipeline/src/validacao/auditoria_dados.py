"""Auditoria da base V3: proveniência, contagens, cobertura temporal, divisão e hashes.

Não executa consultas ao BigQuery; trabalha apenas com os arquivos locais em
data/processed/v3/ e com os artefatos em models/ e artifacts/.

Uso (a partir de tcc-previsor-renda/):
    python -m ml_pipeline.src.validacao.auditoria_dados
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ml_pipeline.src.config.settings import LOWER_INCOME_QUANTILE, UPPER_INCOME_QUANTILE
from ml_pipeline.src.validacao.comum import (
    ARTIFACTS,
    DATA_V3,
    MODELS,
    RESULTS_DIR,
    ROOT,
    TARGET,
    UF_CODE,
    content_hash,
    ensure_dirs,
    file_hashes,
    load_split,
    survey_year,
    uf_code_from_id,
    write_json,
)


def main() -> None:
    ensure_dirs()
    out: dict = {}

    merged = load_split("pnad_merged_v3")
    splits = {s: load_split(s) for s in ["train", "validation", "test"]}

    # ------------------------------------------------------------------
    # 1. Contagens ao longo do pipeline
    # ------------------------------------------------------------------
    n_extraidos = len(merged)
    valid_target = merged[TARGET].notna()
    lo = merged[TARGET].quantile(LOWER_INCOME_QUANTILE)
    hi = merged[TARGET].quantile(UPPER_INCOME_QUANTILE)
    kept = merged[(merged[TARGET] >= lo) & (merged[TARGET] <= hi)]
    contagens = [
        {"etapa": "Extração BigQuery (LIMIT 200000, ORDER BY RAND())", "registros": n_extraidos},
        {"etapa": "Com alvo não nulo", "registros": int(valid_target.sum())},
        {"etapa": f"Após recorte por quantis {LOWER_INCOME_QUANTILE:.0%}-{UPPER_INCOME_QUANTILE:.0%} do alvo", "registros": len(kept)},
        {"etapa": "Treino (70%)", "registros": len(splits["train"])},
        {"etapa": "Validação (15%)", "registros": len(splits["validation"])},
        {"etapa": "Teste (15%)", "registros": len(splits["test"])},
    ]
    pd.DataFrame(contagens).to_csv(RESULTS_DIR / "contagens_pipeline.csv", index=False)
    out["contagens"] = contagens
    out["recorte_outliers"] = {
        "quantil_inferior": LOWER_INCOME_QUANTILE,
        "quantil_superior": UPPER_INCOME_QUANTILE,
        "limite_inferior_rs": float(lo),
        "limite_superior_rs": float(hi),
        "removidos_por_alvo_nulo": int((~valid_target).sum()),
        "removidos_por_quantis": int(valid_target.sum() - len(kept)),
        "observacao": "Quantis calculados sobre a base consolidada inteira (antes da divisão).",
    }
    out["soma_splits_confere"] = int(sum(len(d) for d in splits.values())) == len(kept)

    # ------------------------------------------------------------------
    # 2. Ano da pesquisa recuperado do id_domicilio (validação pelo código de UF)
    # ------------------------------------------------------------------
    uf_from_id = uf_code_from_id(merged)
    uf_declared = merged["sigla_uf"].map(UF_CODE)
    match = uf_from_id == uf_declared
    mismatch = merged.loc[~match]
    out["validacao_ano_por_id"] = {
        "taxa_concordancia_uf": float(match.mean()),
        "discordancias": int((~match).sum()),
        "discordancias_detalhe": (
            mismatch.assign(uf_id=uf_from_id[~match])
            .groupby(["uf_id", "sigla_uf"]).size().reset_index(name="n").to_dict("records")
        ),
        "interpretacao": (
            "Todas as discordâncias correspondem ao código 17 (Tocantins) rotulado como GO: "
            "a base compatibilizada agrega TO a GO (TO foi criado em 1988). Após essa regra, "
            "a concordância é de 100%, o que valida o ano extraído do prefixo do id_domicilio."
        ),
        "concordancia_considerando_to_em_go": float(
            (match | ((uf_from_id == 17) & (merged["sigla_uf"] == "GO"))).mean()
        ),
    }

    yr = survey_year(merged)
    anos = pd.DataFrame({
        "ano": yr,
        "alvo_nulo": merged[TARGET].isna(),
        "renda": merged[TARGET],
    })
    by_year = anos.groupby("ano").agg(
        extraidos=("ano", "size"),
        pct_alvo_nulo=("alvo_nulo", "mean"),
        mediana_renda=("renda", "median"),
        media_renda=("renda", "mean"),
    )
    for s, d in splits.items():
        by_year[f"n_{s}"] = survey_year(d).value_counts()
        by_year[f"n_{s}"] = by_year[f"n_{s}"].fillna(0).astype(int)
    by_year.reset_index().to_csv(RESULTS_DIR / "distribuicao_anos.csv", index=False)
    out["cobertura_temporal"] = {
        "anos_na_extracao": sorted(int(a) for a in yr.unique()),
        "anos_efetivos_modelagem": sorted(int(a) for a in survey_year(splits["train"]).unique()),
        "anos_ausentes_entre_1992_2015": sorted(set(range(1992, 2016)) - set(int(a) for a in yr.unique())),
        "observacao": (
            "1994, 2000 e 2010 não possuem PNAD anual (1994: pesquisa não realizada; 2000 e 2010: anos censitários). "
            "Os registros de 2015 possuem alvo deflacionado 100% nulo e foram eliminados pelo filtro de quantis."
        ),
    }

    # ------------------------------------------------------------------
    # 3. Faltantes por ano (variáveis com quebra de série)
    # ------------------------------------------------------------------
    tr = splits["train"]
    yr_tr = survey_year(tr)
    miss_cols = ["ocupacao_semana", "atividade_ramo_negocio_semana", "zona_urbana", "regiao_metropolitana",
                 "possui_carteira_assinada", "ultimo_grau_frequentado"]
    miss = tr[miss_cols].isna().groupby(yr_tr).mean().round(4)
    miss.reset_index().rename(columns={"index": "ano"}).to_csv(RESULTS_DIR / "faltantes_por_ano_treino.csv", index=False)

    # ------------------------------------------------------------------
    # 4. Independência entre conjuntos (domicílios)
    # ------------------------------------------------------------------
    ids = {s: set(d["id_domicilio"].astype(str)) for s, d in splits.items()}
    te = splits["test"]
    cols_no_id = [c for c in te.columns if c != "id_domicilio"]
    dup_exact = te.merge(tr[cols_no_id].drop_duplicates(), on=cols_no_id, how="inner")
    out["independencia_domicilios"] = {
        "domicilios_unicos_extracao": int(merged["id_domicilio"].nunique()),
        "registros_extracao": n_extraidos,
        "registros_em_domicilio_repetido_extracao": int(merged["id_domicilio"].duplicated(keep=False).sum()),
        "domicilios_comuns_treino_teste": len(ids["train"] & ids["test"]),
        "domicilios_comuns_treino_validacao": len(ids["train"] & ids["validation"]),
        "domicilios_comuns_validacao_teste": len(ids["validation"] & ids["test"]),
        "linhas_teste_com_domicilio_no_treino": int(te["id_domicilio"].astype(str).isin(ids["train"]).sum()),
        "linhas_teste_identicas_a_linha_de_treino": int(len(dup_exact)),
        "observacao": (
            "O id_domicilio inclui o ano no prefixo; a PNAD anual não acompanha pessoas entre anos. "
            "Logo, a repetição de id_domicilio indica moradores distintos do mesmo domicílio no mesmo ano. "
            "A tabela extraída não contém identificador de pessoa (ordem), portanto não é possível "
            "verificar duplicação da mesma pessoa; linhas idênticas em todos os atributos são raras."
        ),
    }

    # ------------------------------------------------------------------
    # 5. Hashes (arquivo e conteúdo)
    # ------------------------------------------------------------------
    hashes = []
    for name in ["pnad_merged_v3", "train", "validation", "test"]:
        p = DATA_V3 / f"{name}.parquet"
        d = load_split(name)
        h = file_hashes(p)
        hashes.append({
            "arquivo": str(p.relative_to(ROOT)),
            "linhas": len(d),
            "colunas": d.shape[1],
            "md5_conteudo_pandas": content_hash(d),
            **h,
        })
    for p in [
        MODELS / "catboost_v5_global.joblib",
        MODELS / "mincer_hybrid_v1.pkl",
        MODELS / "catboost_residual_v1.cbm",
        MODELS / "smearing_hybrid_v1.pkl",
        ARTIFACTS / "mincer_v1" / "model.joblib",
        ARTIFACTS / "mincer_v1" / "smearing.joblib",
        MODELS / "catboost_v6_global.joblib",
    ]:
        hashes.append({"arquivo": str(p.relative_to(ROOT)), **file_hashes(p)})
    pd.DataFrame(hashes).to_csv(RESULTS_DIR / "hashes_artefatos.csv", index=False)
    out["hashes"] = hashes
    out["hash_teste_reportado_confere"] = any(
        h.get("md5_conteudo_pandas") == "9630ddbb831589d2dd50c586b7201ab5" for h in hashes
    )

    # ------------------------------------------------------------------
    # 6. Inventário de colunas
    # ------------------------------------------------------------------
    inv = []
    for c in tr.columns:
        s = tr[c]
        inv.append({
            "coluna": c,
            "dtype": str(s.dtype),
            "pct_nulos_treino": round(float(s.isna().mean()) * 100, 2),
            "n_valores_distintos": int(s.nunique(dropna=True)),
            "exemplos": ", ".join(map(str, s.dropna().astype(str).value_counts().index[:6])),
        })
    pd.DataFrame(inv).to_csv(RESULTS_DIR / "inventario_colunas.csv", index=False)

    # ------------------------------------------------------------------
    # 7. Semântica das categorias (evidência para a auditoria da API)
    # ------------------------------------------------------------------
    sem = {}
    for c in ["sexo", "raca_cor", "posicao_ocupacao", "ultimo_grau_frequentado", "regiao", "zona_urbana",
              "possui_carteira_assinada", "sabe_ler_escrever", "trabalhou_semana"]:
        g = tr.groupby(tr[c].astype(str))[TARGET].agg(["size", "median"])
        g["pct"] = (g["size"] / len(tr) * 100).round(2)
        if c == "ultimo_grau_frequentado":
            g["anos_estudo_mediana"] = tr.groupby(tr[c].astype(str))["anos_estudo"].median()
        sem[c] = g.reset_index().rename(columns={c: "codigo", "size": "n", "median": "renda_mediana"}).to_dict("records")
    sem["posicao_x_carteira"] = (
        pd.crosstab(tr["posicao_ocupacao"].astype(str), tr["possui_carteira_assinada"].astype(str))
        .reset_index().to_dict("records")
    )
    out["semantica_categorias_treino"] = sem

    write_json(out, RESULTS_DIR / "auditoria_dados.json")
    print("Contagens:", contagens)
    print("Concordância UF (com TO->GO):", out["validacao_ano_por_id"]["concordancia_considerando_to_em_go"])
    print("Anos efetivos:", out["cobertura_temporal"]["anos_efetivos_modelagem"])
    print("Independência:", out["independencia_domicilios"])
    print("Hash de teste reportado confere:", out["hash_teste_reportado_confere"])


if __name__ == "__main__":
    main()
