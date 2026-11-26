# -*- coding: utf-8 -*-
"""
monte_carlo_portfolio.py
========================
运用蒙特卡洛方法，结合 A 股企业财报经营指标与市场信用评级，
对投资回报率进行简单预测，并给出投资组合的基础建议。

数据来源
--------
1. 行情（真实）  : data/returns.csv / closes.csv —— 由 prepare_data.py 从
                  tushare `daily` 接口整理而来（MCP 已认证，真实数据）。
2. 财报基本面    : 优先用 tushare_client.live_fetch_fundamentals() 在线抓取
                  （需 2000 积分以上 token）；否则回退到 data/fundamentals_sample.csv
                  （明确标注的示例数据，仅用于演示方法论）。
3. 信用评级      : 优先使用市场机构评级（示例 market_rating 或在线 cb_rating）；
                  缺失时用 Altman Z'' 模型（非金融）/ 杠杆盈利评分（金融）推算。

方法论（简述，详见输出 report.md）
----------------------------------
- 经营指标: 营收增速、净利率、毛利率、ROE、ROA、资产负债率、流动比率。
- 信用评级: 映射为信用利差(credit spread)，作为风险溢价进入预期收益。
- 预期收益: μ = 历史收益基准 + 基本面质量倾斜 + 信用利差风险溢价（再向均值收缩）。
- 蒙特卡洛①: 用真实收益的相关系数矩阵做 Cholesky 分解，生成 N 条相关联的
            1 年期收益情景，得到每只股票收益分布（均值/VaR/亏损概率）。
- 蒙特卡洛②: 在单纯形上随机采样 M 组多头权重，计算组合的收益/波动/夏普，
            描绘有效前沿，选出最大夏普与最小波动组合；并用 scipy 做一次
            均值-方差优化作对照。

免责声明: 本脚本为教学/演示性质，输出不构成任何投资建议。
"""
import os
import sys
import warnings

import numpy as np
import pandas as pd
from scipy.optimize import minimize

warnings.filterwarnings("ignore")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "output")
os.makedirs(OUT_DIR, exist_ok=True)

RF = 0.015
HORIZON_DAYS = 252
N_PATHS = 20000
N_PORT_SAMPLES = 30000
SEED = 42

RATING_NOTCHES = [
    "AAA", "AA+", "AA", "AA-", "A+", "A", "A-",
    "BBB+", "BBB", "BBB-", "BB+", "BB", "BB-",
    "B+", "B", "B-", "CCC+", "CCC", "CCC-", "CC", "C",
]
RATING_SPREAD = {
    "AAA": 0.005, "AA+": 0.007, "AA": 0.009, "AA-": 0.011,
    "A+": 0.013, "A": 0.016, "A-": 0.019,
    "BBB+": 0.023, "BBB": 0.028, "BBB-": 0.034,
    "BB+": 0.042, "BB": 0.052, "BB-": 0.065,
    "B+": 0.080, "B": 0.100, "B-": 0.125,
    "CCC+": 0.15, "CCC": 0.18, "CCC-": 0.22, "CC": 0.28, "C": 0.35,
}
RATING_SCORE = {r: len(RATING_NOTCHES) - i for i, r in enumerate(RATING_NOTCHES)}


def get_spread(rating):
    if pd.isna(rating) or rating not in RATING_SPREAD:
        return np.nan
    return RATING_SPREAD[rating]


def altman_z2_prime(row):
    """非金融企业 Altman Z''（新兴市场版）。
    Z'' = 6.56*X1 + 3.26*X2 + 6.72*X3 + 1.05*X4
    X1 = 营运资本/总资产, X2 = 留存收益/总资产, X3 = EBIT/总资产, X4 = 净资产/总负债
    """
    ta = row.get("total_assets")
    tl = row.get("total_liab")
    eq = row.get("equity")
    ca = row.get("current_assets")
    cl = row.get("current_liab")
    re = row.get("retained_earnings")
    ebit = row.get("ebit")
    if not all(pd.notna(v) and v != 0 for v in [ta, tl, eq]):
        return np.nan, np.nan
    wc = (ca - cl) if pd.notna(ca) and pd.notna(cl) else np.nan
    x1 = wc / ta if pd.notna(wc) else 0.0
    x2 = re / ta if pd.notna(re) else 0.0
    x3 = ebit / ta if pd.notna(ebit) else 0.0
    x4 = eq / tl
    z = 6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4
    if z >= 3.5:
        r = "AAA"
    elif z >= 3.0:
        r = "AA+"
    elif z >= 2.6:
        r = "AA"
    elif z >= 2.2:
        r = "AA-"
    elif z >= 1.9:
        r = "A+"
    elif z >= 1.6:
        r = "A"
    elif z >= 1.3:
        r = "A-"
    elif z >= 1.0:
        r = "BBB+"
    elif z >= 0.7:
        r = "BBB"
    elif z >= 0.4:
        r = "BBB-"
    elif z >= 0.1:
        r = "BB+"
    elif z >= -0.2:
        r = "BB"
    else:
        r = "B+"
    return z, r


def financial_credit_rating(row, roe_mean, eq_ratio_mean):
    """金融企业：用 ROE 与 净资产/总资产（资本充足性）的相对位置映射评级。"""
    roe = row.get("roe")
    ta = row.get("total_assets")
    eq = row.get("equity")
    if not pd.notna(roe) or not pd.notna(ta) or ta == 0:
        return np.nan, np.nan
    eq_ratio = eq / ta
    score = 0.6 * (roe - roe_mean) + 0.4 * (eq_ratio - eq_ratio_mean) * 10
    if score >= 0.04:
        r = "AAA"
    elif score >= 0.02:
        r = "AA+"
    elif score >= 0.00:
        r = "AA"
    elif score >= -0.02:
        r = "AA-"
    elif score >= -0.04:
        r = "A+"
    elif score >= -0.06:
        r = "A"
    else:
        r = "BBB+"
    return score, r


def assign_credit_rating(fund):
    """为每只股票给出：model_rating / market_rating / final_rating / credit_spread / credit_score"""
    fin = fund[fund["is_financial"] == 1]
    nonfin = fund[fund["is_financial"] == 0]
    roe_mean = fund["roe"].mean()
    eq_ratio = (fund["equity"] / fund["total_assets"]).mean()

    res = {}
    for _, row in fund.iterrows():
        ts = row["ts_code"]
        if row["is_financial"] == 1:
            _, mr = financial_credit_rating(row, roe_mean, eq_ratio)
        else:
            _, mr = altman_z2_prime(row)
        market = row.get("market_rating")
        if pd.isna(market) or market == "" or market is None:
            market = row.get("market_rating_sample")
        final = market if (market and pd.notna(market)) else mr
        res[ts] = {
            "model_rating": mr,
            "market_rating": market if (market and pd.notna(market)) else np.nan,
            "final_rating": final,
            "credit_spread": get_spread(final),
            "credit_score": RATING_SCORE.get(final, np.nan),
        }
    return pd.DataFrame.from_dict(res, orient="index").rename_axis("ts_code").reset_index()


def load_universe():
    return pd.read_csv(os.path.join(DATA_DIR, "universe.csv"), dtype={"ts_code": str})


def load_returns():
    rets = pd.read_csv(os.path.join(DATA_DIR, "returns.csv"), index_col=0, parse_dates=True)
    closes = pd.read_csv(os.path.join(DATA_DIR, "closes.csv"), index_col=0, parse_dates=True)
    rets = rets.dropna()
    return rets, closes


def load_fundamentals(stocks):
    """优先在线抓取（需 TUSHARE_TOKEN 且积分足够），否则用示例数据。"""
    tok = os.environ.get("TUSHARE_TOKEN", "")
    live_used = False
    if tok:
        try:
            import tushare_client
            probe = tushare_client.live_fetch_fundamentals([stocks[0]], tok)
            ok = (probe is not None and not probe.empty
                  and "revenue" in probe.columns and probe["revenue"].notna().any())
            if ok:
                df = tushare_client.live_fetch_fundamentals(stocks, tok)
                if df is not None and "revenue" in df.columns and df["revenue"].notna().any():
                    live_used = True
                    return df, live_used
            print("[INFO] 在线财报无有效数据（token 积分不足，需 2000+），改用示例数据。",
                  file=sys.stderr)
        except Exception as e:
            print(f"[WARN] 在线抓取异常，回退示例数据: {e}", file=sys.stderr)
    df = pd.read_csv(os.path.join(DATA_DIR, "fundamentals_sample.csv"), dtype={"ts_code": str})
    return df, live_used


def compute_operating_indicators(fund):
    df = fund.copy()
    df["revenue_growth"] = (df["revenue"] - df["revenue_prev"]) / df["revenue_prev"]
    df["net_margin"] = df["net_income_attr"] / df["revenue"]
    df["gross_margin"] = df["gross_profit"] / df["revenue"]
    df["roe"] = df["net_income_attr"] / df["equity"]
    df["roa"] = df["net_income_attr"] / df["total_assets"]
    df["debt_to_assets"] = df["total_liab"] / df["total_assets"]
    df["current_ratio"] = df["current_assets"] / df["current_liab"]
    df["retained_to_assets"] = df["retained_earnings"] / df["total_assets"]
    df["ebit_to_assets"] = df["ebit"] / df["total_assets"]
    return df


def forecast_expected_returns(indicators, rets):
    """
    结合：历史收益基准 + 基本面质量倾斜 + 信用利差风险溢价。
    返回每只股票的 mu（年化预期收益）、sigma（年化波动）、以及中间量。
    """
    hist = pd.DataFrame({
        "hist_mean_full": rets.mean() * HORIZON_DAYS,
        "hist_std": rets.std() * np.sqrt(HORIZON_DAYS),
        "hist_mean_recent": rets.tail(60).mean() * HORIZON_DAYS,
    })

    def zscore(s):
        s = s.astype(float)
        if s.std(skipna=True) == 0 or pd.isna(s.std(skipna=True)):
            return s * 0
        return (s - s.mean()) / s.std()

    ind = indicators.set_index("ts_code")
    q = pd.DataFrame(index=ind.index)
    q["z_roe"] = zscore(ind["roe"])
    q["z_growth"] = zscore(ind["revenue_growth"])
    q["z_margin"] = zscore(ind["net_margin"])
    q["quality_z"] = (0.5 * q["z_roe"] + 0.3 * q["z_growth"] + 0.2 * q["z_margin"]).clip(-2, 2)

    df = hist.join(q, how="inner")
    df = df.join(ind[["credit_spread", "final_rating", "model_rating", "market_rating"]], how="inner")
    df["credit_spread"] = df["credit_spread"].fillna(df["credit_spread"].median())

    full = df["hist_mean_full"].clip(-0.40, 0.40)
    recent = df["hist_mean_recent"].clip(-0.40, 0.40)
    baseline = 0.5 * full + 0.5 * recent
    df["mu_raw"] = (baseline + df["quality_z"] * 0.02 + df["credit_spread"] * 0.5).clip(-0.25, 0.35)
    shrink = 0.3
    df["mu"] = ((1 - shrink) * df["mu_raw"] + shrink * df["mu_raw"].mean()).clip(-0.20, 0.30)
    df["sigma"] = df["hist_std"]
    return df.reset_index().rename(columns={"index": "ts_code"})


def run_stock_monte_carlo(mu, sigma, corr, n_paths=N_PATHS, seed=SEED):
    """
    生成相关联的 1 年期收益情景矩阵 R (n_paths, n_assets)。
    R[s, i] = mu[i] + sigma[i] * (L @ z)[s, i]，其中 L 是 corr 的 Cholesky。
    返回 R 以及每只股票的分布统计。
    """
    rng = np.random.default_rng(seed)
    n = len(mu)
    C = corr.to_numpy() + np.eye(n) * 1e-8
    L = np.linalg.cholesky(C)
    z = rng.standard_normal((n_paths, n))
    corr_shocks = z @ L.T
    R = mu.to_numpy()[None, :] + sigma.to_numpy()[None, :] * corr_shocks
    return R


def summarize_stock_scenarios(R, names):
    rows = []
    for i, nm in enumerate(names):
        col = R[:, i]
        rows.append({
            "ts_code": nm,
            "mc_mean": col.mean(),
            "mc_median": np.median(col),
            "mc_std": col.std(),
            "mc_var5": np.percentile(col, 5),
            "mc_p95": np.percentile(col, 95),
            "p_loss": float((col < 0).mean()),
            "p_above_rf": float((col > RF).mean()),
        })
    return pd.DataFrame(rows)


def random_weights(n_assets, m, rng):
    """在单纯形上均匀采样 m 组非负权重（Dirichlet(1)）。"""
    u = rng.random((m, n_assets))
    g = -np.log(u)
    return g / g.sum(axis=1, keepdims=True)


def max_sharpe_optimize(mu, cov, rf=RF):
    """scipy 均值-方差优化：最大夏普（仅多头、满仓）。"""
    n = len(mu)
    mu_v = mu.to_numpy()
    cov_v = cov.to_numpy()

    def neg_sharpe(w):
        ret = w @ mu_v
        vol = np.sqrt(w @ cov_v @ w)
        if vol <= 0:
            return 1e9
        return -(ret - rf) / vol

    cons = [{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}]
    bounds = [(0.0, 1.0)] * n
    w0 = np.ones(n) / n
    res = minimize(neg_sharpe, w0, method="SLSQP", bounds=bounds, constraints=cons,
                   options={"maxiter": 500, "ftol": 1e-9})
    return pd.Series(res.x, index=mu.index, name="max_sharpe_opt")


def main():
    print("=" * 72)
    print("A股 蒙特卡洛收益预测与投资组合基础建议")
    print("=" * 72)

    universe = load_universe()
    stocks = universe["ts_code"].tolist()
    rets, closes = load_returns()
    print(f"[1/6] 行情数据: {rets.shape[1]} 只股票 x {rets.shape[0]} 个交易日 "
          f"({rets.index.min().date()} ~ {rets.index.max().date()})")

    fund, live_used = load_fundamentals(stocks)
    src = "在线真实财报" if live_used else "示例财报数据（需 2000+ 积分 token 替换为真实）"
    print(f"[2/6] 基本面数据来源: {src}")

    indicators = compute_operating_indicators(fund)
    credit = assign_credit_rating(indicators)
    indicators = indicators.merge(credit, on="ts_code", how="left")
    print(f"[3/6] 经营指标 & 信用评级计算完成（{len(indicators)} 只）")

    forecast = forecast_expected_returns(indicators, rets)
    print(f"[4/6] 预期收益预测完成（mu 范围 {forecast['mu'].min():.1%} ~ {forecast['mu'].max():.1%}）")

    fc = forecast.set_index("ts_code").loc[rets.columns]
    mu = fc["mu"]
    sigma = fc["sigma"].clip(lower=1e-6)
    corr = rets.corr()
    cov_annual = rets.cov() * HORIZON_DAYS

    R = run_stock_monte_carlo(mu, sigma, corr)
    stock_stats = summarize_stock_scenarios(R, mu.index.tolist())
    print(f"[5/6] 蒙特卡洛个股情景完成（{N_PATHS} 条路径）")

    rng = np.random.default_rng(SEED + 1)
    W = random_weights(len(mu), N_PORT_SAMPLES, rng)
    port_mu = W @ mu.to_numpy()
    port_var = np.einsum("ij,jk,ik->i", W, cov_annual.to_numpy(), W)
    port_sigma = np.sqrt(np.clip(port_var, 0, None))
    port_sharpe = (port_mu - RF) / np.where(port_sigma > 0, port_sigma, np.nan)

    idx_ms = int(np.nanargmax(port_sharpe))
    idx_mv = int(np.nanargmin(port_sigma))
    w_mc_sharpe = pd.Series(W[idx_ms], index=mu.index, name="mc_max_sharpe")
    w_mc_minvol = pd.Series(W[idx_mv], index=mu.index, name="mc_min_vol")
    w_equal = pd.Series(np.ones(len(mu)) / len(mu), index=mu.index, name="equal_weight")
    w_opt = max_sharpe_optimize(mu, cov_annual)

    def port_scenario_stats(w):
        s = R @ w.to_numpy()
        return {
            "mean": s.mean(), "median": np.median(s), "std": s.std(),
            "var5": np.percentile(s, 5), "p95": np.percentile(s, 95),
            "p_loss": float((s < 0).mean()), "sharpe": (s.mean() - RF) / s.std(),
        }

    port_tbl = pd.DataFrame({
        "mc_max_sharpe": w_mc_sharpe,
        "mc_min_vol": w_mc_minvol,
        "equal_weight": w_equal,
        "scipy_max_sharpe": w_opt,
    })
    metrics = []
    for col in port_tbl.columns:
        st = port_scenario_stats(port_tbl[col])
        st["portfolio"] = col
        metrics.append(st)
    port_metrics = pd.DataFrame(metrics).set_index("portfolio")
    print(f"[6/6] 组合蒙特卡洛完成（{N_PORT_SAMPLES} 组权重采样）")

    fc_cols = ["ts_code", "mu", "sigma", "quality_z", "hist_mean_full", "hist_std"]
    out_stock = (indicators.merge(forecast[fc_cols], on="ts_code", how="left")
                 .merge(stock_stats, on="ts_code", how="left")
                 .merge(universe, on="ts_code", how="left"))
    col_order = ["ts_code", "name", "industry", "final_rating", "model_rating",
                 "market_rating", "credit_spread",
                 "revenue_growth", "net_margin", "gross_margin", "roe", "roa",
                 "debt_to_assets", "current_ratio", "quality_z",
                 "hist_mean_full", "hist_std", "mu", "sigma",
                 "mc_mean", "mc_median", "mc_var5", "mc_p95", "p_loss", "p_above_rf"]
    out_stock[col_order].to_csv(os.path.join(OUT_DIR, "stock_forecasts.csv"),
                                index=False, encoding="utf-8-sig")

    port_tbl.to_csv(os.path.join(OUT_DIR, "portfolio_weights.csv"), encoding="utf-8-sig")
    port_metrics.to_csv(os.path.join(OUT_DIR, "portfolio_metrics.csv"), encoding="utf-8-sig")

    scen = pd.DataFrame(R[:300], columns=mu.index)
    scen.insert(0, "scenario_id", np.arange(300))
    scen.to_csv(os.path.join(OUT_DIR, "mc_scenarios_sample.csv"), index=False, encoding="utf-8-sig")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
        plt.rcParams["axes.unicode_minus"] = False
        plot_all(plt, rets, closes, forecast, port_tbl, port_metrics,
                 port_mu, port_sigma, port_sharpe, R, w_mc_sharpe, universe)
        print("[图] 已输出图表到 output/*.png")
    except Exception as e:
        print(f"[图] 图表生成跳过（{e}）", file=sys.stderr)

    write_report(out_stock, port_tbl, port_metrics, live_used, rets, forecast)
    print("\n全部完成。结果文件位于:", OUT_DIR)


def plot_all(plt, rets, closes, forecast, port_tbl, port_metrics,
             port_mu, port_sigma, port_sharpe, R, w_ms, universe):
    name_map = dict(zip(universe["ts_code"], universe["name"]))
    fig, ax = plt.subplots(figsize=(9, 6))
    sc = ax.scatter(port_sigma * 100, port_mu * 100, c=port_sharpe, cmap="viridis",
                    s=4, alpha=0.5)
    plt.colorbar(sc, ax=ax, label="Sharpe")
    for col in port_tbl.columns:
        m = port_metrics.loc[col]
        ax.scatter(m["std"] * 100, m["mean"] * 100, s=120, marker="*",
                   edgecolors="black", label=col, zorder=5)
    ax.set_xlabel("年化波动率 σ (%)")
    ax.set_ylabel("年化预期收益 μ (%)")
    ax.set_title("蒙特卡洛：投资组合有效前沿（30,000 组随机权重）")
    ax.legend(loc="lower right")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "fig_efficient_frontier.png"), dpi=130)
    plt.close(fig)

    s = R @ w_ms.to_numpy()
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(s * 100, bins=80, color="#3a7ca5", alpha=0.85, edgecolor="white")
    ax.axvline(s.mean() * 100, color="red", ls="--", label=f"均值 {s.mean():.1%}")
    ax.axvline(np.percentile(s, 5) * 100, color="orange", ls="--",
               label=f"5% VaR {np.percentile(s, 5):.1%}")
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel("1 年期组合收益率 (%)")
    ax.set_ylabel("情景数")
    ax.set_title("最大夏普组合：蒙特卡洛 1 年期收益分布")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "fig_portfolio_return_dist.png"), dpi=130)
    plt.close(fig)

    w = w_ms.sort_values(ascending=False)
    labels = [f"{name_map.get(t, t)}\n{t}" for t in w.index]
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.bar(range(len(w)), w.values * 100, color="#5b8c5a")
    ax.set_xticks(range(len(w)))
    ax.set_xticklabels(labels, rotation=60, ha="right", fontsize=8)
    ax.set_ylabel("权重 (%)")
    ax.set_title("蒙特卡洛最大夏普组合：建议权重")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "fig_max_sharpe_weights.png"), dpi=130)
    plt.close(fig)

    fc = forecast.set_index("ts_code").loc[rets.columns]
    fig, ax = plt.subplots(figsize=(10, 6))
    for t in fc.index:
        ax.scatter(fc.loc[t, "sigma"] * 100, fc.loc[t, "mu"] * 100, s=60)
        ax.annotate(name_map.get(t, t), (fc.loc[t, "sigma"] * 100, fc.loc[t, "mu"] * 100),
                    fontsize=8, xytext=(4, 4), textcoords="offset points")
    ax.set_xlabel("年化波动率 σ (%)")
    ax.set_ylabel("预期年化收益 μ (%)")
    ax.set_title("个股预期收益-风险散点（含名称）")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "fig_stock_return_risk.png"), dpi=130)
    plt.close(fig)


def write_report(stock, weights, metrics, live_used, rets, forecast):
    name_map = dict(zip(stock["ts_code"], stock["name"]))
    lines = []
    lines.append("# A股蒙特卡洛收益预测与投资组合基础建议\n")
    lines.append(f"- 生成时间: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append(f"- 股票池: {len(stock)} 只 A 股龙头，行情区间 "
                 f"{rets.index.min().date()} ~ {rets.index.max().date()}（{rets.shape[0]} 个交易日）")
    lines.append(f"- 行情数据: **真实**（tushare `daily`）")
    lines.append(f"- 财报/评级数据: {'**真实**（在线抓取）' if live_used else '**示例数据**（需 2000+ 积分 token 替换为真实财报与评级）'}")
    lines.append(f"- 无风险利率: {RF:.1%}  |  模拟期: 1 年 ({HORIZON_DAYS} 个交易日)  |  "
                 f"蒙特卡洛路径: {N_PATHS}  |  组合权重采样: {N_PORT_SAMPLES}\n")

    lines.append("## 一、方法论（简述）\n")
    lines.append("1. **经营指标**：从利润表/资产负债表计算营收增速、净利率、毛利率、ROE、ROA、资产负债率、流动比率。")
    lines.append("2. **信用评级**：优先采用市场机构评级（或 `cb_rating`）；缺失时用 **Altman Z''**（非金融）或杠杆-盈利评分（金融）推算，并映射为信用利差。")
    lines.append("3. **预期收益预测**：`μ = 0.5·历史年化收益 + 0.5·近60日动量 + 质量z·2% + 信用利差·0.5`，再向均值收缩 30%。")
    lines.append("4. **蒙特卡洛① 个股收益分布**：用真实收益的相关系数矩阵做 Cholesky 分解，生成 20,000 条相关联的 1 年收益情景，得到均值/5%VaR/亏损概率。")
    lines.append("5. **蒙特卡洛② 组合优化**：在单纯形上随机采样 30,000 组多头权重，描绘有效前沿，选出最大夏普与最小波动组合，并用 scipy 均值-方差优化对照。\n")

    lines.append("## 二、个股预测一览（按预期收益 μ 降序）\n")
    disp = stock.sort_values("mu", ascending=False)
    lines.append("| 代码 | 名称 | 行业 | 评级 | μ预期 | σ波动 | 5%VaR | 亏损概率 | 营收增速 | ROE | 资产负债率 |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for _, r in disp.iterrows():
        lines.append(
            f"| {r['ts_code']} | {r['name']} | {r['industry']} | {r['final_rating']} "
            f"| {r['mu']:.1%} | {r['sigma']:.1%} | {r['mc_var5']:.1%} "
            f"| {r['p_loss']:.0%} | {r['revenue_growth']:.1%} | {r['roe']:.1%} "
            f"| {r['debt_to_assets']:.0%} |")
    lines.append("")

    lines.append("## 三、投资组合基础建议\n")
    lines.append("### 组合指标对比\n")
    lines.append("| 组合 | 预期收益 | 波动率 | 夏普 | 5%VaR | 亏损概率 |")
    lines.append("|---|---|---|---|---|---|")
    for p in metrics.index:
        m = metrics.loc[p]
        lines.append(f"| {p} | {m['mean']:.1%} | {m['std']:.1%} | {m['sharpe']:.2f} "
                     f"| {m['var5']:.1%} | {m['p_loss']:.0%} |")
    lines.append("")

    lines.append("### 最大夏普组合（蒙特卡洛）建议权重\n")
    w = weights["mc_max_sharpe"].sort_values(ascending=False)
    lines.append("| 代码 | 名称 | 权重 |")
    lines.append("|---|---|---|")
    for t, v in w.items():
        if v > 0.005:
            lines.append(f"| {t} | {name_map.get(t, t)} | {v:.1%} |")
    lines.append("")
    lines.append("### 最小波动组合（蒙特卡洛）建议权重\n")
    w2 = weights["mc_min_vol"].sort_values(ascending=False)
    lines.append("| 代码 | 名称 | 权重 |")
    lines.append("|---|---|---|")
    for t, v in w2.items():
        if v > 0.005:
            lines.append(f"| {t} | {name_map.get(t, t)} | {v:.1%} |")
    lines.append("")

    lines.append("## 四、输出文件清单\n")
    for f in ["stock_forecasts.csv", "portfolio_weights.csv", "portfolio_metrics.csv",
              "mc_scenarios_sample.csv", "fig_efficient_frontier.png",
              "fig_portfolio_return_dist.png", "fig_max_sharpe_weights.png",
              "fig_stock_return_risk.png"]:
        lines.append(f"- `output/{f}`")
    lines.append("")

    lines.append("## 五、重要说明与风险提示\n")
    lines.append("- 本工具为**教学/演示**性质，所有输出**不构成投资建议**。")
    lines.append("- 预期收益模型为简化启发式（历史 + 基本面 + 信用利差），实际收益受宏观、政策、市场情绪等多因素影响，存在重大不确定性。")
    lines.append("- 蒙特卡洛假设收益近似正态分布，未充分刻画肥尾、跳空与流动性风险；真实极端亏损可能大于 5%VaR。")
    lines.append("- 当前环境 tushare token 积分有限，财报与评级使用**示例数据**；设置 `TUSHARE_TOKEN`（2000 积分以上）后，脚本会自动拉取真实的 `income`/`balancesheet`/`fina_indicator`/`cb_rating` 数据覆盖示例数据。")
    lines.append("- 银行业/保险业的资产负债率天然偏高（>90%），Altman Z'' 不适用，脚本对其使用独立的杠杆-盈利评分。\n")

    with open(os.path.join(OUT_DIR, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("[报告] 已写入 output/report.md")


if __name__ == "__main__":
    main()
