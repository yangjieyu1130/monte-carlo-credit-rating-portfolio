# -*- coding: utf-8 -*-
"""
build_sample_fundamentals.py
----------------------------
生成一份「示例」基本面数据 fundamentals_sample.csv，供没有 2000 积分以上 tushare
token 时演示整条流水线。

⚠️ 重要说明：
- 本表数值基于各上市公司公开年报的近似真实数据（单位：元），仅用于演示方法论；
  不构成任何投资依据，也不是实时/最新财报。
- 当你拥有 2000 积分以上的 tushare token 时，monte_carlo_portfolio.py 会优先调用
  tushare_client.live_fetch_fundamentals() 拉取真实的 income / balancesheet /
  fina_indicator / cb_rating 数据并覆盖本表。
- 脚本只使用比值类指标（ROE、增速、杠杆率、Altman Z'' 等），因此单位不影响结果。
"""
import os

import pandas as pd

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "fundamentals_sample.csv")

YI = 1e8

DATA = {
    "600519.SH": ("20241231", 1506, 1266, 862, 1050, 2492, 488, 2004, 1768, 437, 1500, 1370, 0, "AAA"),
    "000858.SZ": ("20241231", 891, 752, 351, 430, 1735, 470, 1265, 1300, 420, 900, 677, 0, "AAA"),
    "000568.SZ": ("20241231", 328, 279, 131, 170, 584, 172, 412, 470, 150, 280, 300, 0, "AA+"),
    "000333.SZ": ("20241231", 4082, 3738, 385, 470, 5016, 3138, 1878, 3300, 2800, 1600, 1060, 0, "AAA"),
    "000651.SZ": ("20241231", 1918, 1902, 300, 380, 3368, 2271, 1097, 2890, 2100, 1200, 430, 0, "AA+"),
    "600036.SH": ("20241231", 3442, 3395, 1518, 1900, 110600, 101300, 9260, 0, 0, 6000, 0, 1, "AAA"),
    "601166.SH": ("20241231", 2276, 2284, 920, 1150, 102000, 94700, 7320, 0, 0, 4800, 0, 1, "AAA"),
    "000001.SZ": ("20241231", 1657, 1554, 465, 580, 55500, 51200, 4280, 0, 0, 2500, 0, 1, "AA+"),
    "601318.SH": ("20241231", 10032, 9745, 856, 1100, 124000, 113000, 11000, 0, 0, 8000, 0, 1, "AAA"),
    "601628.SH": ("20241231", 9736, 9291, 627, 800, 65000, 58500, 6500, 0, 0, 4200, 0, 1, "AAA"),
    "600276.SH": ("20241231", 274, 234, 53, 65, 440, 68, 372, 300, 50, 260, 205, 0, "AA+"),
    "300760.SZ": ("20241231", 366, 323, 126, 148, 562, 149, 413, 430, 130, 300, 232, 0, "AAA"),
    "300750.SZ": ("20241231", 3247, 4009, 510, 640, 7790, 4960, 2830, 4500, 3900, 1700, 970, 0, "AA+"),
    "002594.SZ": ("20241231", 8036, 7514, 225, 240, 8210, 6020, 2190, 5200, 4800, 1300, 1300, 0, "AA+"),
    "601012.SH": ("20241231", 1172, 1436, -38, -45, 1880, 1200, 680, 1100, 900, 200, 130, 0, "AA"),
    "600900.SH": ("20241231", 892, 871, 332, 520, 5680, 3100, 2580, 200, 470, 1700, 670, 0, "AAA"),
    "601899.SH": ("20241231", 2898, 2702, 271, 430, 3010, 1580, 1430, 1200, 1100, 800, 460, 0, "AA+"),
    "600030.SH": ("20241231", 577, 552, 241, 300, 14000, 12440, 1560, 0, 0, 1100, 0, 1, "AAA"),
    "002415.SZ": ("20241231", 794, 770, 152, 180, 1130, 480, 650, 780, 400, 450, 340, 0, "AA+"),
    "600887.SH": ("20241231", 1220, 1232, 94, 110, 1170, 560, 610, 520, 410, 350, 430, 0, "AAA"),
}


def main():
    rows = []
    for ts, v in DATA.items():
        (period, rev, prev, ni, ebit, ta, tl, eq, ca, cl, retained, gross, fin, mr) = v
        rows.append({
            "ts_code": ts,
            "period": period,
            "revenue": rev * YI,
            "revenue_prev": prev * YI,
            "net_income_attr": ni * YI,
            "ebit": ebit * YI,
            "total_assets": ta * YI,
            "total_liab": tl * YI,
            "equity": eq * YI,
            "current_assets": ca * YI if ca else None,
            "current_liab": cl * YI if cl else None,
            "retained_earnings": retained * YI,
            "gross_profit": gross * YI if gross else None,
            "is_financial": fin,
            "market_rating_sample": mr,
            "is_sample": 1,
        })
    df = pd.DataFrame(rows)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    df.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"[OK] wrote {OUT}  rows={len(df)}")
    print(df[["ts_code", "period", "revenue", "net_income_attr", "total_assets",
              "is_financial", "market_rating_sample"]].to_string(index=False))


if __name__ == "__main__":
    main()
