"""Gráficos científicos a partir dos resultados reais em docs/validacao_cientifica/resultados/.

Nenhum dado é simulado: todos os gráficos leem as previsões e tabelas geradas por
avaliacao_complementar.py, auditoria_dados.py e validacao_cruzada_complementar.py.

Uso (a partir de tcc-previsor-renda/):
    python -m ml_pipeline.src.validacao.graficos
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from ml_pipeline.src.validacao.comum import CHARTS_DIR, RESULTS_DIR, TARGET, ensure_dirs, load_split  # noqa: E402

# Paleta categorical validada (3 primeiras posições: seguras para daltonismo em todos os pares)
COR = {"mincer": "#257de0", "catboost": "#f47230", "hibrido": "#00b894", "base": "#9a9a9a"}
TXT, TXT2, GRID = "#191919", "#666666", "#e6e6e6"
NOME = {"mincer": "Mincer (estágio estrutural)", "catboost": "CatBoost V5", "hibrido": "Híbrido V1"}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.labelsize": 10, "axes.edgecolor": "#bdbdbd", "axes.labelcolor": TXT, "text.color": TXT,
    "xtick.color": TXT2, "ytick.color": TXT2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "legend.frameon": False, "figure.dpi": 100, "savefig.bbox": "tight", "savefig.facecolor": "white",
})


def brl(x, _pos=None):
    return "R$ " + f"{x:,.0f}".replace(",", ".")


def dec(x, nd=4):
    return f"{x:.{nd}f}".replace(".", ",")


def save(fig, name):
    fig.savefig(CHARTS_DIR / f"{name}.png", dpi=300)
    fig.savefig(CHARTS_DIR / f"{name}.svg")
    plt.close(fig)
    print("gerado", name)


def fonte(fig, texto="Fonte: elaboração própria; conjunto de teste V3 (n = 25.801)."):
    fig.text(0.01, -0.02, texto, fontsize=8, color=TXT2, ha="left", va="top")


def bar_labels(ax, bars, fmt):
    for b in bars:
        ax.annotate(fmt(b.get_height()), (b.get_x() + b.get_width() / 2, b.get_height()),
                    xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=9, color=TXT)


def main() -> None:
    ensure_dirs()
    pred = pd.read_parquet(RESULTS_DIR / "previsoes_teste.parquet")
    rep = pd.read_csv(RESULTS_DIR / "metricas_reproduzidas.csv").set_index("modelo")
    pair = pd.read_csv(RESULTS_DIR / "comparacao_pareada_subconjunto.csv")
    base = pd.read_csv(RESULTS_DIR / "baselines.csv")
    sens = pd.read_csv(RESULTS_DIR / "sensibilidade_smearing.csv")
    curve = pd.read_csv(RESULTS_DIR / "curva_r2_vs_fator_smearing.csv")
    bands = pd.read_csv(RESULTS_DIR / "desempenho_por_faixa_renda.csv")
    imp = pd.read_csv(RESULTS_DIR / "importancia_variaveis.csv")
    per_year = pd.read_csv(RESULTS_DIR / "desempenho_por_ano.csv")
    cov = pd.read_csv(RESULTS_DIR / "cobertura_intervalos.csv")

    y = pred["renda_observada"].values
    ylog = np.log(y)
    s_struct = float(pair.loc[pair["modelo"] == "componente_mincer_do_hibrido", "smearing"].iloc[0])
    P = {
        "mincer": (np.exp(pred["pred_log_componente_mincer_hibrido"]) * s_struct, pred["pred_log_componente_mincer_hibrido"].values),
        "catboost": (pred["pred_catboost_v5"].values, pred["pred_log_catboost_v5"].values),
        "hibrido": (pred["pred_hibrido_v1"].values, pred["pred_log_hibrido_v1"].values),
    }
    # métricas do artigo (reproduzidas): Mincer = componente estrutural no teste completo
    mrow = pair[pair["modelo"] == "componente_mincer_do_hibrido"].iloc[0]
    M = {
        "mincer": {"r2_log": mrow.r2_log, "r2": mrow.r2, "rmse": mrow.rmse, "mae": mrow.mae},
        "catboost": rep.loc["catboost_v5", ["r2_log", "r2", "rmse", "mae"]].to_dict(),
        "hibrido": rep.loc["hibrido_v1", ["r2_log", "r2", "rmse", "mae"]].to_dict(),
    }
    keys = ["mincer", "catboost", "hibrido"]

    # 1. R² log e R² original ---------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
    for ax, met, tit in [(axes[0], "r2_log", "R² na escala logarítmica"), (axes[1], "r2", "R² na escala original (R$)")]:
        bars = ax.bar([NOME[k] for k in keys], [M[k][met] for k in keys], color=[COR[k] for k in keys], width=0.6)
        bar_labels(ax, bars, dec)
        ax.set_title(tit)
        ax.set_ylim(0, 0.7)
        ax.tick_params(axis="x", labelsize=9)
    axes[0].set_ylabel("Coeficiente de determinação (R²)")
    fig.suptitle("Comparação do R² dos modelos no conjunto de teste (valores do artigo, reproduzidos)", y=1.02, fontsize=12)
    fonte(fig, "Fonte: elaboração própria; teste V3 (n = 25.801). Fatores de smearing: Mincer 1,2539; CatBoost V5 1,0; Híbrido 1,2539.")
    save(fig, "01_r2_modelos")

    # 2. RMSE e MAE --------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    for ax, met, tit in [(axes[0], "rmse", "RMSE"), (axes[1], "mae", "MAE")]:
        bars = ax.bar([NOME[k] for k in keys], [M[k][met] for k in keys], color=[COR[k] for k in keys], width=0.6)
        bar_labels(ax, bars, lambda v: brl(v).replace("R$ ", "R$ ") if v > 0 else "")
        ax.set_title(f"{tit} (R$)")
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(brl))
        ax.tick_params(axis="x", labelsize=9)
        ax.set_ylim(0, max(M[k][met] for k in keys) * 1.18)
    fig.suptitle("Erros na escala monetária no conjunto de teste", y=1.02, fontsize=12)
    fonte(fig)
    save(fig, "02_rmse_mae_modelos")

    # 3. Observado x previsto ----------------------------------------------------
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.4), sharex=True, sharey=True)
    lim = (50, 10000)
    for ax, k in zip(axes, keys):
        p = P[k][0]
        ax.hexbin(y, p, xscale="log", yscale="log", gridsize=45, cmap="Blues", mincnt=1, bins="log",
                  extent=(np.log10(lim[0]), np.log10(lim[1]), np.log10(lim[0]), np.log10(lim[1])))
        ax.plot(lim, lim, color=TXT, lw=1, ls="--")
        ax.set_xlim(lim)
        ax.set_ylim(lim)
        ax.set_title(f"{NOME[k]}\nR² log = {dec(M[k]['r2_log'])}", fontsize=11)
        ax.set_xlabel("Renda observada (R$, escala log)")
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(brl))
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(brl))
    axes[0].set_ylabel("Renda prevista (R$, escala log)")
    fig.suptitle("Valores observados versus previstos (densidade de pontos; linha tracejada = previsão perfeita)", y=1.04, fontsize=12)
    fonte(fig)
    save(fig, "03_observado_vs_previsto")

    # 4. Distribuição dos resíduos (escala log) -----------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    edges = np.linspace(-3, 3, 121)
    for k in keys:
        r = ylog - P[k][1]
        axes[0].hist(r, bins=edges, histtype="step", lw=2, color=COR[k], label=f"{NOME[k]} (dp = {dec(np.std(r), 3)})", density=True)
    axes[0].axvline(0, color=TXT2, lw=1)
    axes[0].set_title("Resíduos na escala logarítmica")
    axes[0].set_xlabel("log(renda observada) − log(renda prevista)")
    axes[0].set_ylabel("Densidade")
    axes[0].legend(fontsize=8, loc="upper left")
    edges_rs = np.linspace(-4000, 4000, 161)
    for k in keys:
        r = y - P[k][0]
        axes[1].hist(r, bins=edges_rs, histtype="step", lw=2, color=COR[k], label=NOME[k], density=True)
    axes[1].axvline(0, color=TXT2, lw=1)
    axes[1].set_title("Resíduos na escala monetária")
    axes[1].set_xlabel("Renda observada − prevista (R$)")
    axes[1].xaxis.set_major_formatter(mticker.FuncFormatter(brl))
    axes[1].tick_params(axis="x", labelsize=8)
    axes[1].legend(fontsize=8)
    fig.suptitle("Distribuição dos resíduos no conjunto de teste", y=1.02, fontsize=12)
    fonte(fig, "Fonte: elaboração própria; teste V3 (n = 25.801). Resíduos monetários truncados em ±R$ 4.000 apenas para visualização.")
    save(fig, "04_distribuicao_residuos")

    # 5. Resíduos x previstos ----------------------------------------------------
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), sharey=True)
    for ax, k in zip(axes, keys):
        pl = P[k][1]
        r = ylog - pl
        ax.hexbin(pl, r, gridsize=45, cmap="Blues", mincnt=1, bins="log", extent=(4.5, 9.2, -3.5, 3.5))
        q = pd.qcut(pl, 20, labels=False)
        g = pd.DataFrame({"x": pl, "r": r, "q": q}).groupby("q")
        ax.plot(g["x"].mean(), g["r"].mean(), color=COR[k], lw=2.2, marker="o", ms=4, label="média por vintil")
        ax.plot(g["x"].mean(), g["r"].std(), color=TXT, lw=1.2, ls=":", label="desvio padrão por vintil")
        ax.axhline(0, color=TXT2, lw=1)
        ax.set_title(NOME[k], fontsize=11)
        ax.set_xlabel("Previsão em log da renda")
        ax.set_ylim(-3.5, 3.5)
    axes[0].set_ylabel("Resíduo em log")
    axes[0].legend(fontsize=8, loc="lower left")
    fig.suptitle("Resíduos versus valores previstos (escala logarítmica)", y=1.02, fontsize=12)
    fonte(fig)
    save(fig, "05_residuos_vs_previstos")

    # 6. Erros por faixa de renda (decis) -----------------------------------------
    d = bands[bands["estrategia"] == "decis_teste_completo"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4))
    for k, nome in [("catboost", "CatBoost V5"), ("hibrido", "Híbrido V1")]:
        s = d[d["modelo"] == nome]
        axes[0].plot(s["faixa"], s["mae"], marker="o", ms=6, lw=2, color=COR[k], label=nome)
        axes[1].plot(s["faixa"], s["erro_medio_com_sinal"], marker="o", ms=6, lw=2, color=COR[k], label=nome)
    axes[1].axhline(0, color=TXT2, lw=1)
    lims = d.drop_duplicates("faixa")
    ticks = [f"D{int(f)}\n≤{brl(b).replace('R$ ', '')}" for f, b in zip(lims["faixa"], lims["limite_superior_rs"])]
    for ax in axes:
        ax.set_xticks(lims["faixa"])
        ax.set_xticklabels(ticks, fontsize=8)
        ax.set_xlabel("Decil da renda observada (limite superior em R$)")
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(brl))
    axes[0].legend(fontsize=9, loc="upper left")
    axes[1].legend(fontsize=9, loc="lower left")
    axes[0].set_title("Erro absoluto médio (MAE) por decil")
    axes[1].set_title("Erro médio com sinal (previsto − observado)")
    axes[1].text(0.98, 0.97, "acima de 0: superestimação\nabaixo de 0: subestimação", transform=axes[1].transAxes,
                 ha="right", va="top", fontsize=8, color=TXT2)
    fig.suptitle("Desempenho por faixa de renda observada (decis do conjunto de teste)", y=1.02, fontsize=12)
    fonte(fig)
    save(fig, "06_erros_por_faixa_renda")

    # 7. Importância das variáveis -------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.2))
    for ax, (mod, tit, cor) in zip(axes, [("catboost_v5", "CatBoost V5 (16 atributos)", COR["catboost"]),
                                          ("catboost_residual_hibrido", "CatBoost residual do híbrido (22 atributos)", COR["hibrido"])]):
        s = imp[imp["modelo"] == mod].sort_values("prediction_values_change_pct", ascending=True).tail(12)
        bars = ax.barh(s["atributo"], s["prediction_values_change_pct"], color=cor, height=0.65)
        for b in bars:
            ax.annotate(dec(b.get_width(), 1) + "%", (b.get_width(), b.get_y() + b.get_height() / 2), xytext=(3, 0),
                        textcoords="offset points", va="center", fontsize=8, color=TXT)
        ax.set_title(tit, fontsize=11)
        ax.set_xlabel("Importância (PredictionValuesChange, % do total)")
        ax.grid(axis="y", visible=False)
        ax.set_xlim(0, s["prediction_values_change_pct"].max() * 1.18)
    fig.suptitle("Importância preditiva das variáveis (12 maiores; não implica causalidade)", y=1.02, fontsize=12)
    fonte(fig, "Fonte: elaboração própria; importâncias nativas do CatBoost calculadas a partir dos artefatos finais.")
    save(fig, "07_importancia_variaveis")

    # 8. Validação cruzada ---------------------------------------------------------
    cv_path = RESULTS_DIR / "cv_folds.csv"
    if cv_path.exists():
        cv = pd.read_csv(cv_path)
        series = [
            ("A", "catboost_cv_original", "sem_smearing", "CatBoost (script original)", COR["catboost"]),
            ("A", "hibrido_cv_original", "sem_smearing", "Híbrido (script original)", COR["hibrido"]),
            ("B", "catboost_v5", "sem_smearing", "CatBoost V5 (GroupKFold)", COR["catboost"]),
            ("B", "hibrido_v1", "sem_smearing", "Híbrido V1 (GroupKFold)", COR["hibrido"]),
            ("B", "componente_mincer_do_hibrido", "smearing_duan_treino", "Mincer estrutural (GroupKFold)", COR["mincer"]),
        ]
        series = [s for s in series if ((cv.protocolo == s[0]) & (cv.modelo == s[1]) & (cv.variante == s[2])).any()]
        if series:
            fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True)
            labels = [s[3] for s in series]
            # escala original: smearing de Duan consistente (resíduos finais de treino de cada fold)
            duan = {"catboost_cv_original": "smearing_duan_treino", "hibrido_cv_original": "smearing_duan_final",
                    "catboost_v5": "smearing_duan_treino", "hibrido_v1": "smearing_duan_final",
                    "componente_mincer_do_hibrido": "smearing_duan_treino"}
            for ax, met, tit in [(axes[0], "r2_log", "R² na escala logarítmica"), (axes[1], "r2", "R² na escala original (Duan consistente)")]:
                for i, (pr, mo, va, lab, cor) in enumerate(series):
                    var = va if met == "r2_log" else duan[mo]
                    v = cv[(cv.protocolo == pr) & (cv.modelo == mo) & (cv.variante == var)][met].values
                    marker = "o" if pr == "A" else "s"
                    ax.scatter(v, np.full_like(v, i, dtype=float), color=cor, s=40, marker=marker, zorder=3,
                               edgecolor="white", linewidth=1)
                    ax.errorbar(v.mean(), i, xerr=np.std(v), fmt="|", color=TXT, ms=16, capsize=4, lw=1.2, zorder=4)
                    ax.annotate(f"{dec(v.mean())} ± {dec(np.std(v))}", (v.max(), i), xytext=(8, 0), textcoords="offset points",
                                va="center", fontsize=8, color=TXT)
                ax.set_title(tit, fontsize=11)
                ax.set_xlabel("R² por fold (traço = média ± desvio padrão)")
                ax.grid(axis="y", visible=False)
            axes[0].set_yticks(range(len(labels)))
            axes[0].set_yticklabels(labels, fontsize=9)
            axes[0].invert_yaxis()
            for ax in axes:
                lo, hi = ax.get_xlim()
                ax.set_xlim(lo, hi + (hi - lo) * 0.35)
            fig.suptitle("Validação cruzada em 5 folds sobre o treino V3 (n = 120.402)", y=1.02, fontsize=12)
            fonte(fig, "Fonte: elaboração própria. Círculos: replicação dos scripts originais (KFold). Quadrados: protocolo corrigido (GroupKFold por domicílio).\n"
                       "Escala original: fator de Duan estimado nos resíduos finais de treino de cada fold, para todos os modelos.")
            save(fig, "08_validacao_cruzada")

    # 9. Distribuição da renda ---------------------------------------------------
    tr = load_split("train")[TARGET].values
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    axes[0].hist(tr, bins=np.linspace(0, 9500, 96), color=COR["mincer"], edgecolor="white", linewidth=0.3)
    axes[0].axvline(np.median(tr), color=TXT, lw=1.2, ls="--")
    axes[0].axvline(np.mean(tr), color=COR["catboost"], lw=1.5)
    axes[0].annotate(f"mediana {brl(np.median(tr))}", (np.median(tr), axes[0].get_ylim()[1] * 0.9), xytext=(6, 0), textcoords="offset points", fontsize=8)
    axes[0].annotate(f"média {brl(np.mean(tr))}", (np.mean(tr), axes[0].get_ylim()[1] * 0.75), xytext=(6, 0), textcoords="offset points", fontsize=8)
    axes[0].set_title("Escala original")
    axes[0].set_xlabel("Renda mensal deflacionada (R$)")
    axes[0].xaxis.set_major_formatter(mticker.FuncFormatter(brl))
    axes[0].tick_params(axis="x", labelsize=8)
    axes[0].set_ylabel("Número de pessoas")
    axes[1].hist(np.log(tr), bins=80, color=COR["mincer"], edgecolor="white", linewidth=0.3)
    axes[1].set_title("Escala logarítmica")
    axes[1].set_xlabel("log(renda mensal deflacionada)")
    fig.suptitle(f"Distribuição da variável-alvo no treino V3 (n = {len(tr):,})".replace(",", "."), y=1.02, fontsize=12)
    fonte(fig, "Fonte: elaboração própria; PNAD anual compatibilizada (Base dos Dados), 1992–2014, após recorte 1%–99%.")
    save(fig, "09_distribuicao_renda")

    # 10. Baselines ingênuas -------------------------------------------------------
    rows = [("Média do treino", base.loc[base.modelo == "baseline_media_treino"].iloc[0], COR["base"]),
            ("Mediana do treino", base.loc[base.modelo == "baseline_mediana_treino"].iloc[0], COR["base"])]
    names = [r[0] for r in rows] + [NOME[k] for k in keys]
    rmse = [r[1].rmse for r in rows] + [M[k]["rmse"] for k in keys]
    mae = [r[1].mae for r in rows] + [M[k]["mae"] for k in keys]
    cols = [r[2] for r in rows] + [COR[k] for k in keys]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4))
    for ax, vals, tit in [(axes[0], rmse, "RMSE (R$)"), (axes[1], mae, "MAE (R$)")]:
        bars = ax.bar(names, vals, color=cols, width=0.62)
        bar_labels(ax, bars, brl)
        ax.set_title(tit)
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(brl))
        ax.tick_params(axis="x", labelsize=8, rotation=15)
        ax.set_ylim(0, max(vals) * 1.15)
    fig.suptitle("Modelos versus baselines ingênuas (previsão constante) no conjunto de teste", y=1.02, fontsize=12)
    fonte(fig, "Fonte: elaboração própria; teste V3 (n = 25.801). Baselines: R² original = −0,0001 (média) e −0,1086 (mediana).")
    save(fig, "10_comparacao_baselines")

    # 11. Sensibilidade ao smearing -------------------------------------------------
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    for k, mod in [("catboost", "catboost_v5"), ("hibrido", "hibrido_v1")]:
        c = curve[curve.modelo == mod]
        ax.plot(c["fator"], c["r2"], color=COR[k], lw=2, label=NOME[k])
    pts = [
        ("catboost_v5", "armazenado_no_artefato (1,0 = sem correção)", "catboost", "V5 no artigo", (8, -4), "left"),
        ("catboost_v5", "duan_residuos_treino", "catboost", "V5 com Duan (treino)", (-12, -42), "right"),
        ("hibrido_v1", "armazenado_no_artefato (resíduos do estágio Mincer)", "hibrido", "Híbrido no artigo", (8, 10), "left"),
        ("hibrido_v1", "duan_residuos_finais_treino", "hibrido", "Híbrido com Duan (treino)", (4, -40), "left"),
    ]
    for mod, var, k, lab, off, ha in pts:
        r = sens[(sens.modelo == mod) & (sens.variante == var)].iloc[0]
        ax.scatter(r.smearing, r.r2, s=70, color=COR[k], edgecolor="white", linewidth=2, zorder=4)
        ax.annotate(f"{lab}: {dec(r.smearing)}\nR² = {dec(r.r2)}", (r.smearing, r.r2), xytext=off, ha=ha,
                    textcoords="offset points", fontsize=8, color=TXT)
    ax.set_xlabel("Fator multiplicativo aplicado a exp(previsão em log)")
    ax.set_ylabel("R² na escala original")
    ax.set_title("Sensibilidade do R² original ao fator de retransformação (smearing)")
    ax.legend(fontsize=9, loc="lower center")
    fonte(fig, "Fonte: elaboração própria; teste V3. Curva diagnóstica: não utilizada para escolher fatores (que vêm do treino/validação).")
    save(fig, "11_sensibilidade_smearing")

    # 12. Viés temporal por ano -------------------------------------------------------
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for k, mod in [("catboost", "catboost_v5"), ("hibrido", "hibrido_v1")]:
        s = per_year[per_year.modelo == mod]
        ax.plot(s["ano"], s["residuo_log_medio"], marker="o", ms=6, lw=2, color=COR[k], label=NOME[k])
    ax.axhline(0, color=TXT2, lw=1)
    ax.set_xticks(sorted(per_year["ano"].unique()))
    ax.tick_params(axis="x", labelsize=8, rotation=45)
    ax.set_ylabel("Resíduo médio em log\n(>0: modelo subestima)")
    ax.set_xlabel("Ano da PNAD (recuperado do prefixo de id_domicilio)")
    ax.set_title("Viés médio por ano da pesquisa: o ano não é atributo dos modelos")
    ax.legend(fontsize=9)
    fonte(fig)
    save(fig, "12_residuo_medio_por_ano")

    # 13. Cobertura do intervalo da API ----------------------------------------------
    fig, ax = plt.subplots(figsize=(10, 4.2))
    labels_cov = {
        "API (sigma=0,5737; bounds x smearing 1,2539)": "Fórmula atual da API",
        "log-normal sem smearing nos limites (sigma=0,5737)": "Sem smearing nos limites",
        "quantis empíricos 2,5%-97,5% dos resíduos de validação (split conformal)": "Quantis empíricos (validação)",
    }
    cov2 = cov[cov["variante"].isin(labels_cov)]
    x = np.arange(5)
    w = 0.26
    for i, (_, r) in enumerate(cov2.iterrows()):
        vals = [r[f"cobertura_quintil_previsto_{q}_pct"] for q in range(1, 6)]
        bars = ax.bar(x + (i - 1) * w, vals, width=w - 0.02, color=[COR["mincer"], COR["catboost"], COR["hibrido"]][i],
                      label=f"{labels_cov[r['variante']]} (global {dec(r['cobertura_teste_pct'], 1)}%)")
    ax.axhline(95, color=TXT, lw=1, ls="--")
    ax.annotate("nominal 95%", (4.45, 95), xytext=(0, 3), textcoords="offset points", fontsize=8, ha="right")
    ax.set_ylim(80, 100)
    ax.set_xticks(x)
    ax.set_xticklabels([f"Q{q}" for q in range(1, 6)])
    ax.set_xlabel("Quintil da renda prevista pelo Híbrido V1")
    ax.set_ylabel("Cobertura empírica no teste (%)")
    ax.set_title("Cobertura do intervalo aproximado de 95% (modelo híbrido)")
    ax.legend(fontsize=8, loc="lower center", ncol=1)
    fonte(fig, "Fonte: elaboração própria; teste V3. O sigma da API (0,5737) foi estimado nos resíduos do próprio teste.")
    save(fig, "13_cobertura_intervalos")


if __name__ == "__main__":
    main()
