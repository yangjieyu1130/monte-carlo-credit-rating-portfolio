# -*- coding: utf-8 -*-
"""
prepare_data.py
---------------
把 tushare MCP 抓取并落盘到本地的日线 / 股票基础信息原始响应，解析成干净的 CSV，
供 monte_carlo_portfolio.py 使用。

原始文件默认从仓库根目录下的 raw/ 读取，也可用环境变量 MCP_OUTPUT_DIR 指定目录。
脚本会自动扫描目录内所有 *.txt 并按内容识别：含 trade_date 的视为日线行情，
含 name / list_date 的视为股票基础信息，因此无需维护额外的文件名映射表。

MCP 落盘文件的文本格式为：
    The MCP server responded with: [{"type":"text","text":"[{...json...}]"}]
外层是一个 JSON 数组，取 [0]["text"] 再做一次 json.loads 即得到行数据。
"""
import json
import os
import sys

import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
RAW_DIR = os.environ.get("MCP_OUTPUT_DIR", os.path.join(BASE_DIR, "raw"))
os.makedirs(DATA_DIR, exist_ok=True)

UNIVERSE = [
    "600519.SH", "000858.SZ", "000568.SZ", "000333.SZ", "000651.SZ",
    "600036.SH", "601166.SH", "000001.SZ", "601318.SH", "601628.SH",
    "600276.SH", "300760.SZ", "300750.SZ", "002594.SZ", "601012.SH",
    "600900.SH", "601899.SH", "600030.SH", "002415.SZ", "600887.SH",
]


def parse_mcp_file(path):
    """解析 MCP 落盘文件，返回 list[dict]。"""
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    marker = "responded with: "
    idx = content.find(marker)
    if idx < 0:
        raise ValueError(f"cannot find marker in {path}")
    raw = content[idx + len(marker):].strip()
    last = raw.rfind("]")
    if last >= 0:
        raw = raw[: last + 1]
    outer = json.loads(raw)
    inner_text = outer[0]["text"]
    return json.loads(inner_text)


def scan_raw_dir(raw_dir):
    """扫描原始目录，返回 (日线字典 ts_code -> DataFrame, 股票基础信息 DataFrame)。"""
    daily = {}
    basic = None
    for fn in sorted(f for f in os.listdir(raw_dir) if f.lower().endswith(".txt")):
        path = os.path.join(raw_dir, fn)
        try:
            rows = parse_mcp_file(path)
        except Exception as e:
            print(f"[WARN] 跳过无法解析的文件 {fn}: {e}", file=sys.stderr)
            continue
        if not rows or not isinstance(rows[0], dict):
            continue
        df = pd.DataFrame(rows)
        if "trade_date" in df.columns and "ts_code" in df.columns:
            for code, g in df.groupby("ts_code"):
                if code not in daily or len(g) > len(daily[code]):
                    daily[code] = g
        elif {"name", "list_date", "ts_code"}.issubset(df.columns):
            basic = df if basic is None else pd.concat([basic, df], ignore_index=True)
    return daily, basic


def main():
    if not os.path.isdir(RAW_DIR):
        print(f"[ERROR] 未找到原始数据目录: {RAW_DIR}", file=sys.stderr)
        print("请把 tushare MCP 落盘的 *.txt 放入该目录，或设置环境变量 MCP_OUTPUT_DIR；"
              "若只想复现结果，data/ 下已包含处理好的 CSV，可直接运行 monte_carlo_portfolio.py。",
              file=sys.stderr)
        sys.exit(1)

    daily, basic = scan_raw_dir(RAW_DIR)
    codes = [c for c in UNIVERSE if c in daily]
    missing = [c for c in UNIVERSE if c not in daily]
    if missing:
        print(f"[WARN] 缺少以下股票的日线原始文件: {', '.join(missing)}", file=sys.stderr)
    if not codes:
        print("[ERROR] 原始目录中未识别到任何日线数据。", file=sys.stderr)
        sys.exit(1)

    frames = []
    for ts in codes:
        df = daily[ts].copy()
        df["trade_date"] = pd.to_datetime(df["trade_date"], format="%Y%m%d")
        df["close"] = pd.to_numeric(df["close"], errors="coerce")
        df["pct_chg"] = pd.to_numeric(df["pct_chg"], errors="coerce")
        frames.append(df[["ts_code", "trade_date", "close", "pct_chg"]])
        print(f"  {ts}: {len(df)} rows  {df['trade_date'].min().date()} ~ {df['trade_date'].max().date()}")

    panel = pd.concat(frames, ignore_index=True)
    panel = panel.sort_values(["ts_code", "trade_date"]).reset_index(drop=True)

    panel.to_csv(os.path.join(DATA_DIR, "daily_panel.csv"), index=False, encoding="utf-8-sig")

    closes = panel.pivot(index="trade_date", columns="ts_code", values="close").sort_index()
    closes.to_csv(os.path.join(DATA_DIR, "closes.csv"), encoding="utf-8-sig")

    rets = panel.pivot(index="trade_date", columns="ts_code", values="pct_chg").sort_index() / 100.0
    rets.to_csv(os.path.join(DATA_DIR, "returns.csv"), encoding="utf-8-sig")

    print(f"\n[OK] daily_panel.csv  rows={len(panel)}  stocks={panel['ts_code'].nunique()}")
    print(f"[OK] closes.csv / returns.csv  shape={closes.shape}")

    uni_rows = []
    for ts in UNIVERSE:
        hit = basic[basic["ts_code"] == ts] if basic is not None else None
        if hit is not None and not hit.empty:
            r = hit.iloc[0]
            uni_rows.append({
                "ts_code": ts,
                "name": r.get("name", ""),
                "industry": r.get("industry", ""),
                "area": r.get("area", ""),
                "market": r.get("market", ""),
                "list_date": r.get("list_date", ""),
            })
        else:
            uni_rows.append({"ts_code": ts, "name": "", "industry": "", "area": "",
                             "market": "", "list_date": ""})
    uni = pd.DataFrame(uni_rows)
    uni.to_csv(os.path.join(DATA_DIR, "universe.csv"), index=False, encoding="utf-8-sig")
    print(f"[OK] universe.csv  rows={len(uni)}")
    print(uni.to_string(index=False))


if __name__ == "__main__":
    main()
