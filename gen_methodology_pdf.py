# -*- coding: utf-8 -*-
"""
生成「A股蒙特卡洛收益预测与投资组合优化 — 方法论说明」PDF。
依赖 reportlab；中文字体使用 Windows 自带的微软雅黑。
"""
import os

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, KeepTogether,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE_DIR, "output")
os.makedirs(OUT_DIR, exist_ok=True)
PDF_PATH = os.path.join(OUT_DIR, "methodology.pdf")

FONT_CANDIDATES = [
    ("C:/Windows/Fonts/msyh.ttc", 0),
    ("C:/Windows/Fonts/msyh.ttf", 0),
    ("C:/Windows/Fonts/simhei.ttf", 0),
    ("C:/Windows/Fonts/simsun.ttc", 0),
    ("/System/Library/Fonts/PingFang.ttc", 0),
    ("/System/Library/Fonts/STHeiti Light.ttc", 0),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0),
    ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
    ("/usr/share/fonts/truetype/arphic/uming.ttc", 0),
]
BOLD_CANDIDATES = [
    ("C:/Windows/Fonts/msyhbd.ttc", 0),
    ("C:/Windows/Fonts/simhei.ttf", 0),
    ("/System/Library/Fonts/PingFang.ttc", 0),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 0),
]


def _find_font(candidates):
    """返回候选列表中第一个存在的 (路径, 子字体索引)。"""
    for path, idx in candidates:
        if os.path.exists(path):
            return path, idx
    return None, 0


REG_PATH, REG_IDX = _find_font(FONT_CANDIDATES)
if REG_PATH is None:
    raise RuntimeError("未找到可用中文字体，请在 FONT_CANDIDATES 中补充本机字体路径")
pdfmetrics.registerFont(TTFont("YaHei", REG_PATH, subfontIndex=REG_IDX))

BOLD_PATH, BOLD_IDX = _find_font(BOLD_CANDIDATES)
if BOLD_PATH is None:
    BOLD_PATH, BOLD_IDX = REG_PATH, REG_IDX
pdfmetrics.registerFont(TTFont("YaHei-Bold", BOLD_PATH, subfontIndex=BOLD_IDX))
pdfmetrics.registerFontFamily(
    "YaHei", normal="YaHei", bold="YaHei-Bold",
    italic="YaHei", boldItalic="YaHei-Bold",
)

PRIMARY = colors.HexColor("#1f3a5f")
ACCENT = colors.HexColor("#2e6f95")
LIGHT = colors.HexColor("#eef2f7")
GREY = colors.HexColor("#6b7280")

styles = getSampleStyleSheet()

S_TITLE = ParagraphStyle("TitleCN", parent=styles["Title"], fontName="YaHei-Bold",
                         fontSize=22, leading=30, textColor=PRIMARY, alignment=TA_CENTER,
                         spaceAfter=6)
S_SUB = ParagraphStyle("SubCN", parent=styles["Normal"], fontName="YaHei",
                       fontSize=11, leading=16, textColor=GREY, alignment=TA_CENTER,
                       spaceAfter=18)
S_H1 = ParagraphStyle("H1CN", parent=styles["Heading1"], fontName="YaHei-Bold",
                      fontSize=15, leading=22, textColor=PRIMARY, spaceBefore=14,
                      spaceAfter=8)
S_H2 = ParagraphStyle("H2CN", parent=styles["Heading2"], fontName="YaHei-Bold",
                      fontSize=12.5, leading=19, textColor=ACCENT, spaceBefore=10,
                      spaceAfter=6)
S_H3 = ParagraphStyle("H3CN", parent=styles["Heading3"], fontName="YaHei-Bold",
                      fontSize=11, leading=16, textColor=PRIMARY, spaceBefore=6,
                      spaceAfter=3)
S_BODY = ParagraphStyle("BodyCN", parent=styles["Normal"], fontName="YaHei",
                        fontSize=10.5, leading=17, textColor=colors.black,
                        alignment=TA_JUSTIFY, spaceAfter=6)
S_BULLET = ParagraphStyle("BulletCN", parent=S_BODY, leftIndent=14, bulletIndent=2,
                          spaceAfter=3)
S_CELL = ParagraphStyle("CellCN", parent=styles["Normal"], fontName="YaHei",
                        fontSize=9, leading=13, alignment=TA_LEFT)
S_CELLC = ParagraphStyle("CellCCN", parent=S_CELL, alignment=TA_CENTER)
S_CELLH = ParagraphStyle("CellHCN", parent=S_CELL, fontName="YaHei-Bold",
                         textColor=colors.white, alignment=TA_CENTER)
S_NOTE = ParagraphStyle("NoteCN", parent=S_BODY, fontSize=9.5, leading=15,
                        textColor=GREY, leftIndent=4, spaceAfter=4)
S_FORMULA = ParagraphStyle("FormulaCN", parent=S_BODY, fontName="YaHei-Bold",
                           fontSize=11, leading=18, textColor=PRIMARY,
                           alignment=TA_CENTER, spaceBefore=4, spaceAfter=4)


def p(text, style=S_BODY):
    return Paragraph(text, style)


def bullets(items):
    return [Paragraph("• " + t, S_BULLET) for t in items]


def make_table(data, col_widths, header=True, align_center_cols=None):
    align_center_cols = align_center_cols or []
    rows = []
    for r, row in enumerate(data):
        cells = []
        for c, val in enumerate(row):
            if r == 0 and header:
                st = S_CELLH
            elif c in align_center_cols:
                st = S_CELLC
            else:
                st = S_CELL
            cells.append(Paragraph(str(val), st))
        rows.append(cells)
    tbl = Table(rows, colWidths=col_widths, repeatRows=1 if header else 0)
    ts = TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY) if header else ("BACKGROUND", (0, 0), (0, 0), colors.white),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white) if header else ("TEXTCOLOR", (0, 0), (0, 0), colors.black),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c8d0db")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ])
    tbl.setStyle(ts)
    return tbl


def on_page(canvas, doc):
    canvas.saveState()
    canvas.setFont("YaHei", 8)
    canvas.setFillColor(GREY)
    page = canvas.getPageNumber()
    text = f"A股蒙特卡洛收益预测与投资组合优化 · 方法论说明  —  第 {page} 页"
    canvas.drawCentredString(A4[0] / 2.0, 10 * mm, text)
    canvas.setStrokeColor(colors.HexColor("#c8d0db"))
    canvas.line(15 * mm, 13 * mm, A4[0] - 15 * mm, 13 * mm)
    canvas.restoreState()


def load_portfolio_metrics():
    import pandas as pd
    path = os.path.join(OUT_DIR, "portfolio_metrics.csv")
    if not os.path.exists(path):
        return None
    return pd.read_csv(path, index_col=0)


def build_story():
    story = []
    story.append(p("A股蒙特卡洛收益预测与投资组合优化", S_TITLE))
    story.append(p("方法论说明", S_SUB))
    story.append(p("结合 A 股企业财报经营指标 + 市场信用评级 + 蒙特卡洛模拟，"
                   "对个股预期收益进行预测，并给出多头投资组合的基础优化建议。", S_BODY))
    story.append(Spacer(1, 6))
    info = [
        ["项目", "内容"],
        ["股票池", "20 只 A 股龙头（消费 / 金融 / 医药 / 新能源 / 公用事业等）"],
        ["行情区间", "2024-11-26 ~ 2026-11-25，共 485 个交易日（tushare daily，真实数据）"],
        ["财报与评级", "当前为示例数据（tushare token 积分不足，需 2000+ 积分切换为真实数据）"],
        ["模拟期 / 无风险利率", "1 年（252 交易日） / 1.5%"],
        ["蒙特卡洛路径 / 权重采样", "20,000 条个股情景 / 30,000 组组合权重"],
        ["随机种子", "42（结果可复现）"],
    ]
    story.append(make_table(info, [45 * mm, 120 * mm]))
    story.append(Spacer(1, 4))

    story.append(p("一、项目概述", S_H1))
    story.append(p("本项目演示一套「自上而下」的量化投研工作流：先用企业财报计算经营质量指标，"
                   "再据此推算（或采用市场）信用评级并映射为信用利差；结合历史行情与基本面质量，"
                   "形成每只股票的年化预期收益 μ 与波动 σ；最后通过两层蒙特卡洛模拟——"
                   "第一层生成个股相关联的收益情景，第二层在权重单纯形上采样搜索有效前沿——"
                   "输出最大夏普、最小波动等组合的基础建议。", S_BODY))
    story.append(p("整套流程为<b>教学 / 演示</b>性质，所有输出均<b>不构成投资建议</b>。", S_BODY))

    story.append(p("二、数据来源与处理", S_H1))
    story.append(p("2.1 行情数据（真实）", S_H2))
    story.append(p("通过 tushare <font name='YaHei-Bold'>daily</font> 接口抓取 20 只股票近 2 年日线，"
                   "由 <font name='YaHei'>prepare_data.py</font> 解析并落地为 "
                   "<font name='YaHei'>data/closes.csv</font> 与 "
                   "<font name='YaHei'>data/returns.csv</font>。日收益率采用简单收益率 "
                   "r<sub>t</sub> = P<sub>t</sub>/P<sub>t-1</sub> − 1，并据此估计年化波动与相关系数矩阵。", S_BODY))
    story.append(p("2.2 基本面数据（示例优先，在线回退）", S_H2))
    story.append(p("优先调用 <font name='YaHei'>tushare_client.live_fetch_fundamentals()</font> "
                   "在线抓取 <font name='YaHei'>income / balancesheet / fina_indicator</font>；"
                   "若 TUSHARE_TOKEN 缺失或积分不足（当前环境即此情形），则回退到 "
                   "<font name='YaHei'>data/fundamentals_sample.csv</font>（已明确标注为示例数据）。"
                   "脚本会先用 1 只股票做探测，避免对全市场白跑失败请求。", S_BODY))
    story.append(p("2.3 信用评级数据", S_H2))
    story.append(p("优先采用市场机构评级（<font name='YaHei'>market_rating</font>，或在线 "
                   "<font name='YaHei'>cb_rating</font>）；缺失时由 Altman Z''（非金融）"
                   "或杠杆-盈利评分（金融）推算。最终评级取「市场评级优先，模型评级兜底」。", S_BODY))

    story.append(p("三、经营指标体系", S_H1))
    story.append(p("从利润表与资产负债表原始科目计算以下 7 项核心经营指标：", S_BODY))
    ind_rows = [
        ["指标", "计算口径", "经济含义"],
        ["营收增速", "(revenue − revenue_prev) / revenue_prev", "成长性"],
        ["净利率", "net_income_attr / revenue", "盈利效率"],
        ["毛利率", "gross_profit / revenue", "产品竞争力"],
        ["ROE", "net_income_attr / equity", "股东回报"],
        ["ROA", "net_income_attr / total_assets", "资产盈利效率"],
        ["资产负债率", "total_liab / total_assets", "杠杆水平"],
        ["流动比率", "current_assets / current_liab", "短期偿债能力"],
    ]
    story.append(make_table(ind_rows, [30 * mm, 75 * mm, 60 * mm]))

    story.append(p("四、信用评级模型", S_H1))
    story.append(p("4.1 非金融企业：Altman Z''（新兴市场版）", S_H2))
    story.append(p("对非金融企业，使用新兴市场版本的 Altman Z'' 评分：", S_BODY))
    story.append(p("Z'' = 6.56·X<sub>1</sub> + 3.26·X<sub>2</sub> + 6.72·X<sub>3</sub> + 1.05·X<sub>4</sub>", S_FORMULA))
    story.append(p("其中：X<sub>1</sub> = 营运资本 / 总资产 = (流动资产 − 流动负债) / 总资产；"
                   "X<sub>2</sub> = 留存收益 / 总资产；X<sub>3</sub> = EBIT / 总资产；"
                   "X<sub>4</sub> = 净资产 / 总负债。", S_BODY))
    story.append(p("再按 Z'' 分段映射为信用评级（节选）：", S_BODY))
    z_rows = [
        ["Z'' 区间", "≥3.5", "3.0~3.5", "2.6~3.0", "2.2~2.6", "1.9~2.2", "1.6~1.9", "1.3~1.6", "1.0~1.3", "<1.0"],
        ["映射评级", "AAA", "AA+", "AA", "AA-", "A+", "A", "A-", "BBB+", "≤BBB"],
    ]
    story.append(make_table(z_rows, [22 * mm] + [14 * mm] * 9, align_center_cols=list(range(10))))
    story.append(p("4.2 金融企业：杠杆-盈利评分", S_H2))
    story.append(p("银行 / 保险 / 证券的资产负债率天然偏高（通常 >90%），Altman Z'' 不再适用。"
                   "对金融企业改用相对位置评分：", S_BODY))
    story.append(p("score = 0.6·(ROE − ROE<sub>均值</sub>) + 0.4·(权益/总资产 − 均值)·10", S_FORMULA))
    story.append(p("再按 score 分段映射（≥0.04→AAA，0.02~0.04→AA+，0~0.02→AA，"
                   "−0.02~0→AA-，−0.04~−0.02→A+，−0.06~−0.04→A，否则 BBB+）。", S_BODY))
    story.append(p("4.3 信用利差映射", S_H2))
    story.append(p("最终评级按「市场评级优先、模型评级兜底」确定，并映射为年化信用利差 credit_spread "
                   "（作为风险溢价进入预期收益模型）。精选映射如下：", S_BODY))
    sp_rows = [
        ["评级", "AAA", "AA+", "AA", "AA-", "A+", "A", "A-", "BBB+", "BBB", "BBB-", "BB+"],
        ["利差", "0.5%", "0.7%", "0.9%", "1.1%", "1.3%", "1.6%", "1.9%", "2.3%", "2.8%", "3.4%", "4.2%"],
        ["评级", "BB", "BB-", "B+", "B", "B-", "CCC+", "CCC", "CCC-", "CC", "C", "—"],
        ["利差", "5.2%", "6.5%", "8.0%", "10.0%", "12.5%", "15%", "18%", "22%", "28%", "35%", "—"],
    ]
    story.append(make_table(sp_rows, [22 * mm] + [12 * mm] * 10, align_center_cols=list(range(11))))

    story.append(PageBreak())
    story.append(p("五、预期收益预测模型", S_H1))
    story.append(p("个股年化预期收益 μ 由「历史收益基准 + 基本面质量倾斜 + 信用利差风险溢价」合成，"
                   "并向截面均值收缩，避免极端估值造成失真。", S_BODY))
    story.append(p("5.1 历史收益基准", S_H2))
    story.extend(bullets([
        "hist_mean_full = 全样本日收益均值 × 252，clip 至 [−40%, +40%]",
        "hist_mean_recent = 近 60 个交易日动量 × 252，clip 至 [−40%, +40%]",
        "baseline = 0.5 × hist_mean_full + 0.5 × hist_mean_recent",
        "sigma (年化波动) = 日收益标准差 × √252",
    ]))
    story.append(p("5.2 基本面质量分 quality_z", S_H2))
    story.append(p("将 ROE、营收增速、净利率在横截面上做 z-score 标准化，再加权合成并截断：", S_BODY))
    story.append(p("quality_z = (0.5·z<sub>ROE</sub> + 0.3·z<sub>growth</sub> + 0.2·z<sub>margin</sub>)，clip 至 [−2, +2]", S_FORMULA))
    story.append(p("5.3 合成原始预期收益 μ_raw", S_H2))
    story.append(p("μ_raw = baseline + quality_z × 2% + credit_spread × 0.5，clip 至 [−25%, +35%]", S_FORMULA))
    story.append(p("5.4 均值收缩 → 最终 μ", S_H2))
    story.append(p("为抑制极端值，向横截面均值收缩 30%：", S_BODY))
    story.append(p("μ = 0.7 × μ_raw + 0.3 × mean(μ_raw)，再 clip 至 [−20%, +30%]", S_FORMULA))
    story.append(p("各 clip 区间的作用：限制崩盘/暴涨个股的年化放大效应，使组合优化不被单一极端标的绑架。", S_NOTE))

    story.append(p("六、蒙特卡洛模拟 ①：个股收益分布", S_H1))
    story.append(p("基于真实收益的相关系数矩阵，生成 20,000 条相互关联的 1 年期收益情景。", S_BODY))
    story.append(p("6.1 关联冲击生成（Cholesky 分解）", S_H2))
    story.append(p("设 n 只股票的相关系数矩阵为 ρ，先做正则化 C = ρ + I·1e-8 保证正定，"
                   "再做 Cholesky 分解 C = L·L<sup>T</sup>。抽取标准正态随机矩阵 "
                   "Z ~ N(0,1)，维度 (n_paths × n)，构造关联冲击：", S_BODY))
    story.append(p("corr_shocks = Z · L<sup>T</sup>", S_FORMULA))
    story.append(p("6.2 情景收益矩阵", S_H2))
    story.append(p("R[s, i] = μ<sub>i</sub> + σ<sub>i</sub> · corr_shocks[s, i]", S_FORMULA))
    story.append(p("R 为 (n_paths × n) 的 1 年期收益情景矩阵，每一列对应一只股票的收益分布。"
                   "由于使用了相关系数矩阵的 Cholesky 分解，各股票情景之间保留了真实的线性相关性。", S_BODY))
    story.append(p("6.3 输出统计量", S_H2))
    story.extend(bullets([
        "mc_mean / mc_median：情景均值与中位数",
        "mc_std：情景波动（应接近 σ）",
        "mc_var5：5% 分位数 = 5% VaR（1 年期）",
        "mc_p95：95% 分位数",
        "p_loss：亏损概率 = P(R < 0)",
        "p_above_rf：跑赢无风险利率的概率 = P(R > 1.5%)",
    ]))

    story.append(p("七、蒙特卡洛模拟 ②：组合优化", S_H1))
    story.append(p("在权重单纯形上随机采样 30,000 组多头权重，描绘有效前沿并挑选候选组合，"
                   "再用 scipy 做一次均值-方差优化作为对照。", S_BODY))
    story.append(p("7.1 单纯形权重采样（Dirichlet(1)）", S_H2))
    story.append(p("抽取 U ~ Uniform(0,1) 的 (m × n) 矩阵，令 g = −ln(U)，则 "
                   "w = g / rowsum(g) 服从 Dirichlet(1)，即在「非负、和为 1」的单纯形上均匀采样，"
                   "天然满足仅多头、满仓约束。", S_BODY))
    story.append(p("7.2 组合指标计算", S_H2))
    story.extend(bullets([
        "组合预期收益：port_mu = W · μ",
        "组合波动：port_σ = √( W · Σ · W<sup>T</sup> )，其中 Σ = 日收益协方差 × 252（年化）",
        "组合夏普：Sharpe = (port_mu − r<sub>f</sub>) / port_σ，r<sub>f</sub> = 1.5%",
    ]))
    story.append(p("7.3 候选组合选取", S_H2))
    story.extend(bullets([
        "mc_max_sharpe：30,000 组中夏普最大的组合",
        "mc_min_vol：30,000 组中波动最小的组合",
        "equal_weight：等权基准（1/n）",
        "scipy_max_sharpe：用 scipy.optimize.minimize (SLSQP) 求解约束最大化夏普，作为对照",
    ]))
    story.append(p("7.4 组合情景统计", S_H2))
    story.append(p("对每个候选组合权重 w，将其作用到第一层的个股情景矩阵 R 上：s = R · w，"
                   "得到该组合的 20,000 条 1 年期收益情景，进而计算均值、波动、5% VaR、亏损概率等。"
                   "这一步使「组合层面的尾部风险」与「个股情景」保持一致。", S_BODY))

    story.append(PageBreak())
    story.append(p("八、关键参数设定", S_H1))
    param_rows = [
        ["参数", "取值", "说明"],
        ["无风险利率 RF", "1.5%", "用于夏普比率与跑赢概率计算"],
        ["模拟期 HORIZON_DAYS", "252", "1 年交易日，用于年化"],
        ["蒙特卡洛路径 N_PATHS", "20,000", "第一层个股情景数"],
        ["权重采样 N_PORT_SAMPLES", "30,000", "第二层组合权重采样数"],
        ["随机种子 SEED", "42", "保证结果可复现"],
        ["质量分权重", "ROE 0.5 / 增速 0.3 / 净利率 0.2", "合成 quality_z"],
        ["μ_raw clip 区间", "[−25%, +35%]", "限制合成阶段极端值"],
        ["最终 μ clip 区间", "[−20%, +30%]", "收缩后再次截断"],
        ["均值收缩系数", "0.30", "向截面均值收缩 30%"],
        ["历史动量窗口", "近 60 个交易日", "hist_mean_recent"],
    ]
    story.append(make_table(param_rows, [45 * mm, 45 * mm, 75 * mm]))

    story.append(p("九、输出说明与结果摘要", S_H1))
    story.append(p("9.1 输出文件清单", S_H2))
    story.extend(bullets([
        "output/stock_forecasts.csv：个股经营指标、评级、μ/σ 与蒙特卡洛统计",
        "output/portfolio_weights.csv：各候选组合的权重",
        "output/portfolio_metrics.csv：各候选组合的收益/波动/夏普/VaR",
        "output/mc_scenarios_sample.csv：前 300 条个股情景样本",
        "output/fig_efficient_frontier.png：有效前沿散点图",
        "output/fig_portfolio_return_dist.png：最大夏普组合收益分布",
        "output/fig_max_sharpe_weights.png：最大夏普组合权重",
        "output/fig_stock_return_risk.png：个股 μ-σ 散点",
        "output/report.md：Markdown 版摘要报告",
    ]))
    story.append(p("9.2 组合指标对比（基于 seed=42 复现）", S_H2))
    metrics = load_portfolio_metrics()
    if metrics is not None:
        m_rows = [["组合", "预期收益", "波动率", "夏普", "5% VaR", "亏损概率"]]
        name_map = {
            "mc_max_sharpe": "蒙特卡洛·最大夏普",
            "mc_min_vol": "蒙特卡洛·最小波动",
            "equal_weight": "等权基准",
            "scipy_max_sharpe": "scipy·均值方差(对照)",
        }
        for col in metrics.index:
            r = metrics.loc[col]
            m_rows.append([
                name_map.get(col, col),
                f"{r['mean']*100:.1f}%", f"{r['std']*100:.1f}%",
                f"{r['sharpe']:.2f}", f"{r['var5']*100:.1f}%",
                f"{r['p_loss']*100:.0f}%",
            ])
        story.append(make_table(m_rows, [48 * mm, 24 * mm, 22 * mm, 20 * mm, 24 * mm, 24 * mm],
                                align_center_cols=[1, 2, 3, 4, 5]))
    else:
        story.append(p("（未找到 output/portfolio_metrics.csv，结果表略。请先运行主脚本。）", S_NOTE))

    story.append(p("十、风险提示与免责声明", S_H1))
    story.extend(bullets([
        "本工具为教学 / 演示性质，所有输出不构成任何投资建议。",
        "预期收益模型为简化启发式（历史 + 基本面 + 信用利差），实际收益受宏观、政策、市场情绪等多因素影响，存在重大不确定性。",
        "蒙特卡洛假设收益近似正态分布，未充分刻画肥尾、跳空与流动性风险；真实极端亏损可能大于 5% VaR。",
        "当前环境 tushare token 积分有限，财报与评级使用示例数据；设置 TUSHARE_TOKEN（2000 积分以上）后，脚本会自动拉取真实数据覆盖示例数据。",
        "银行业 / 保险业的资产负债率天然偏高（>90%），Altman Z'' 不适用，脚本对其使用独立的杠杆-盈利评分。",
        "历史业绩不代表未来表现；相关性结构可能在市场压力下骤变，使基于历史相关系数的情景低估真实尾部相关性。",
    ]))
    story.append(Spacer(1, 8))
    story.append(p("— 文档结束 —", S_SUB))
    return story


def main():
    doc = SimpleDocTemplate(
        PDF_PATH, pagesize=A4,
        leftMargin=15 * mm, rightMargin=15 * mm,
        topMargin=15 * mm, bottomMargin=16 * mm,
        title="A股蒙特卡洛收益预测与投资组合优化-方法论说明",
        author="mc_portfolio",
    )
    story = build_story()
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    size_kb = os.path.getsize(PDF_PATH) / 1024.0
    print(f"PDF generated: {PDF_PATH} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
