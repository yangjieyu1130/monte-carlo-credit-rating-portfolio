# -*- coding: utf-8 -*-
"""
tushare_client.py
-----------------
通过 tushare 官方 HTTP 接口在线抓取数据（需要你自己的 tushare token）。

⚠️ 接口权限说明（tushare 积分要求，2026 年口径，仅供参考）：
    - daily / daily_basic / stock_basic / trade_cal : 基础积分（120 分起可用，
      但 daily_basic 频率受限）
    - income / balancesheet / cashflow / fina_indicator : 需要 2000 积分以上
    - cb_rating（可转债/主体评级）: 通常需要 2000 积分以上
若 token 积分不足，接口会返回 code=40203；本模块会捕获并降级（对应字段留空），
不会中断主流程——此时主脚本会回退到 data/fundamentals_sample.csv 演示数据。
"""
import json
import os
import sys
import time
import urllib.request

import pandas as pd

BASE_URL = "https://api.tushare.pro"


def _post(api_name, token, params, fields=""):
    """调用一次 tushare 接口，返回 list[dict]；失败返回空列表并打印原因。"""
    body = json.dumps({
        "api_name": api_name,
        "token": token,
        "params": params,
        "fields": fields,
    }).encode("utf-8")
    req = urllib.request.Request(
        BASE_URL, data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            parsed = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[tushare] {api_name} 请求异常: {e}", file=sys.stderr)
        return []
    if int(parsed.get("code", -1)) != 0:
        print(f"[tushare] {api_name} 错误 code={parsed.get('code')} "
              f"msg={parsed.get('msg')}", file=sys.stderr)
        return []
    data = parsed.get("data") or {}
    fields_list = data.get("fields") or []
    items = data.get("items") or []
    return [dict(zip(fields_list, row)) for row in items]


def live_fetch_fundamentals(stocks, token, period="20241231", prev_period="20231231"):
    """
    抓取真实财报数据，返回与 fundamentals_sample.csv 同构的 DataFrame：
        ts_code, period, revenue, revenue_prev, net_income_attr, ebit,
        total_assets, total_liab, equity, current_assets, current_liab,
        retained_earnings, gross_profit, is_financial, market_rating(留空), is_sample=0
    任一字段抓不到则为 NaN，不影响其它字段。
    """
    rows = []
    for i, ts in enumerate(stocks, 1):
        print(f"[tushare] ({i}/{len(stocks)}) fetch {ts} ...", file=sys.stderr)
        row = {"ts_code": ts, "period": period, "is_sample": 0, "market_rating": None}

        inc = _post("income", token, {"ts_code": ts, "period": period},
                    "ts_code,total_revenue,revenue,n_income_attr_p,ebit,oper_cost")
        inc_prev = _post("income", token, {"ts_code": ts, "period": prev_period},
                         "ts_code,total_revenue,revenue")
        if inc:
            r = inc[0]
            row["revenue"] = r.get("total_revenue") or r.get("revenue")
            row["net_income_attr"] = r.get("n_income_attr_p")
            row["ebit"] = r.get("ebit")
            rev = r.get("total_revenue") or r.get("revenue")
            cost = r.get("oper_cost")
            if rev is not None and cost is not None:
                row["gross_profit"] = rev - cost
        if inc_prev:
            rp = inc_prev[0]
            row["revenue_prev"] = rp.get("total_revenue") or rp.get("revenue")

        bs = _post("balancesheet", token, {"ts_code": ts, "period": period},
                   "ts_code,total_assets,total_liab,total_hldr_eqy_exc_min_int,"
                   "total_cur_assets,total_cur_liab,undistr_porfit,surplus_rese")
        if bs:
            b = bs[0]
            row["total_assets"] = b.get("total_assets")
            row["total_liab"] = b.get("total_liab")
            row["equity"] = b.get("total_hldr_eqy_exc_min_int")
            row["current_assets"] = b.get("total_cur_assets")
            row["current_liab"] = b.get("total_cur_liab")
            und = b.get("undistr_porfit") or 0
            sur = b.get("surplus_rese") or 0
            if und or sur:
                row["retained_earnings"] = und + sur

        row["is_financial"] = 0

        time.sleep(0.35)
        rows.append(row)

    return pd.DataFrame(rows)


def live_fetch_daily_basic(stocks, token, trade_date):
    """抓取某交易日的估值快照（pe/pb/ps/dv/total_mv）。"""
    raw = _post("daily_basic", token, {"trade_date": trade_date},
                "ts_code,trade_date,close,pe_ttm,pb,ps_ttm,dv_ttm,total_mv,turnover_rate")
    df = pd.DataFrame(raw)
    if df.empty:
        return df
    return df[df["ts_code"].isin(stocks)].reset_index(drop=True)


if __name__ == "__main__":
    tok = os.environ.get("TUSHARE_TOKEN", "")
    if not tok:
        print("未设置环境变量 TUSHARE_TOKEN，跳过在线抓取自测。")
        sys.exit(0)
    df = live_fetch_fundamentals(["600519.SH"], tok)
    print(df.to_string(index=False))
