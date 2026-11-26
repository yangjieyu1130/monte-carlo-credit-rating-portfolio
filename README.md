# 蒙特卡罗方法下的信用评级及投资建议

结合 A 股企业财报经营指标与市场信用评级，用蒙特卡洛方法对个股年度投资回报做概率预测，并在有效前沿上给出多头投资组合的基础优化建议。

> 本项目为教学 / 演示性质，所有输出**不构成投资建议**。

## 方法论概览

1. **经营指标**：从利润表 / 资产负债表计算营收增速、净利率、毛利率、ROE、ROA、资产负债率、流动比率。
2. **信用评级**：优先采用市场机构评级；缺失时用 **Altman Z''**（非金融企业）或杠杆-盈利评分（金融企业）推算，并映射为信用利差。
3. **预期收益**：`μ = 0.5·历史年化收益 + 0.5·近60日动量 + quality_z·2% + credit_spread·0.5`，再向截面均值收缩 30%。
4. **蒙特卡洛① 个股情景**：对真实收益的相关系数矩阵做 Cholesky 分解，生成 20,000 条相关联的 1 年期收益情景，统计均值 / 5% VaR / 亏损概率。
5. **蒙特卡洛② 组合优化**：在权重单纯形上按 Dirichlet(1) 采样 30,000 组多头权重，描绘有效前沿，选取最大夏普与最小波动组合，并用 scipy 均值-方差优化做对照。

完整推导见 [`output/methodology.pdf`](output/methodology.pdf)。

## 目录结构

```
.
├── monte_carlo_portfolio.py     # 主脚本：指标 → 评级 → 预期收益 → 蒙特卡洛 → 组合优化 → 报告
├── prepare_data.py              # 解析 tushare 原始落盘文件 → data/ 下的干净 CSV
├── tushare_client.py            # 通过 tushare HTTP 接口在线抓取财报（需 token）
├── build_sample_fundamentals.py # 生成示例基本面数据
├── gen_methodology_pdf.py       # 生成方法论说明 PDF
├── data/                        # 输入数据（行情真实、财报为示例）
└── output/                      # 结果：CSV / PNG 图表 / report.md / methodology.pdf
```

## 环境要求

- Python 3.8+
- 依赖见 `requirements.txt`

## 快速开始

```bash
pip install -r requirements.txt
python monte_carlo_portfolio.py     # 产出 output/ 下的结果与图表
python gen_methodology_pdf.py       # 生成 output/methodology.pdf
```

默认直接使用 `data/` 中已处理好的数据，无需任何外部账号即可完整跑通。

### 可选：使用真实财报数据

设置 tushare token（`income` / `balancesheet` / `fina_indicator` 需 2000 积分以上），主脚本会自动优先拉取真实财报，失败则回退到示例数据：

```bash
# Windows PowerShell
$env:TUSHARE_TOKEN="your_token"
# Linux / macOS
export TUSHARE_TOKEN=your_token

python monte_carlo_portfolio.py
```

### 可选：从原始落盘文件重建行情

若你手上有 tushare MCP 抓取的原始 `*.txt` 响应文件，放入 `raw/`（或用环境变量 `MCP_OUTPUT_DIR` 指定目录）后运行：

```bash
python prepare_data.py
```

脚本会自动扫描目录、按内容识别日线与股票基础信息文件，无需维护文件名映射。

## 数据说明

| 数据 | 来源 | 说明 |
|---|---|---|
| 行情（日线） | tushare `daily` | 20 只 A 股龙头，2024-11-26 ~ 2026-11-25，485 个交易日，**真实数据** |
| 财报 | `data/fundamentals_sample.csv` | **示例数据**，基于公开年报的近似值，仅用于演示方法论 |
| 信用评级 | 市场评级优先，模型评级兜底 | 示例评级 + Altman Z'' / 杠杆-盈利评分 |

## 输出文件

- `output/stock_forecasts.csv`：个股经营指标、评级、μ / σ 与蒙特卡洛统计
- `output/portfolio_weights.csv`：各候选组合权重
- `output/portfolio_metrics.csv`：各候选组合收益 / 波动 / 夏普 / VaR
- `output/mc_scenarios_sample.csv`：前 300 条个股情景样本
- `output/fig_*.png`：有效前沿、收益分布、权重、个股风险收益散点
- `output/report.md`：Markdown 摘要报告
- `output/methodology.pdf`：方法论说明

## 主要限制

- 预期收益模型为简化启发式，未刻画宏观、政策与流动性冲击。
- 蒙特卡洛假设收益近似正态，未充分建模肥尾与跳空，真实极端亏损可能大于 5% VaR。
- 银行业 / 保险业资产负债率天然偏高（>90%），Altman Z'' 不适用，改用独立的杠杆-盈利评分。
- 历史相关系数在市场压力下可能失效，导致情景低估尾部相关性。

## 免责声明

本项目仅供学习与研究使用，不构成任何投资建议。据此操作，风险自负。
