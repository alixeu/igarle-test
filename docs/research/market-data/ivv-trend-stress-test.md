# IVV 月度趋势经得起晚一天切换吗

**这版规则没有显示稳定的收益优势。** 2021–2025 年，用上一月末的 12 个月总收益决定持有 IVV 或现金，下一交易日按基金净值模拟切换，累计比一直持有少 0.80 个百分点。晚一个交易日切换就多出 3.82 个百分点。五年里只有一次中途离场和回补，无法据此选定更好的时间。保留反例，停止本版收益主张的晋级。

这是 [Carm1ne 复现流程](../technical-methods/carm1ne-quant-research.md)在 igarle 的第一次离线试算。日期已在[此前的 IVV 诊断](ivv-forecast-and-factor-controls.md)中揭晓。本次没有未见留出、实际委托或 AI 预测。数字只用于验证[实验室怎样发现脆弱的结果](../../design/04-research/falsification-and-independent-review.md)。[复算代码](verification-tools/check_trend_replication.py)

## 先核论文，再核改了什么

[Moskowitz、Ooi 和 Pedersen 的论文 §4.1、式 5](https://w4.stern.nyu.edu/facdir/lpederse/papers/TimeSeriesMomentum.pdf)用过去 12 个月超额收益的符号决定多空，按事前波动率缩放，每月调整。单个合约按 40% 年化波动率缩放，分散组合在原样本的年化波动率约 12%。取 [AQR 公开的原论文数据](https://www.aqr.com/Insights/Datasets/Time-Series-Momentum-Original-Paper-Data)中 1985 年 1 月至 2009 年 12 月的 300 个 `TSMOM` 月收益，样本标准差乘 `√12` 得 **12.3298%**。这是对已发布组合序列的核算，缺少 58 个底层合约的逐期决策复原。

[Carm1ne 的版本](https://github.com/Carm1ne6/quant-strategies/blob/0338f66b88e6244a773ae98d2e17332cb0e8c92e/strategies/aqr-tsmom/strategy.py#L19-L46)使用 16 只 ETF 的总收益，保留多空和波动缩放。这里仅借用月末回看与正负方向。为贴合单 ETF 研究范围，改用 IVV，取消做空、波动缩放和杠杆。因此本页无法检验原论文多资产组合的收益，也没有复现作者帖中的曲线。

## 八个场景共用一笔起始资金

2026-12-14 取 [iShares 发行人工作簿](https://www.blackrock.com/varnish-api/blk-one01-product-data/product-data/api/v1/get-fund-document?appType=PRODUCT_PAGE&appSubType=ISHARES&targetSite=us-ishares&locale=en_US&portfolioId=239726&component=fundDownload&userType=individual)、[FRED 股票日历代理](https://fred.stlouisfed.org/graph/fredgraph.csv?id=SP500&cosd=2015-01-01&coed=2025-12-31)和 [French 日频因子](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip)。2018–2025 年有标普收盘的 2,011 天与因子日期一致，均有 IVV 净值。2018–2020 年只作预热。两份账户在 2021-01-04 从等额现金开始，2025-12-31 统一清算，共 1,255 个会话。

- 持有 IVV 的当日增长倍数为 `(本日 NAV + 除息日每份分配额) / 上日 NAV`，假设当日全额再投资。现金按 French 的 `RF` 日收益结算，未把它作为信号。实际账户可得利息、到账日和再投资成本待核。
- 每月最后一个会话收盘后，用过去 N 个完整月的 IVV 增长倍数连乘，大于 1 转持 IVV，否则持现金。下一个会话先结算旧仓再换仓，新持仓从再下一段收益开始生效。持有对照只在首日买入，末日卖出。延迟测试只推迟候选，含首次入场，对照保持固定。
- 单边成本 `f` 为成交额的比例，10 bp 即 0.001。全额买入后资产为 `现金 / (1 + f)`，卖出到账 `资产 × (1 − f)`，保持仓位不收费。每日按换仓后净值相对含初始资金的历史峰值算回撤。各行差值从未舍入结果计算。

| 仅改变这一项 | 趋势累计收益 | 持有累计收益 | 趋势减持有（百分点） | 趋势最大回撤 |
|---|---:|---:|---:|---:|
| **主设定 · 12 个月，单边 10 bp** | **97.60%** | **98.40%** | **−0.80** | **−18.75%** |
| 零成本 | 98.40% | 98.80% | −0.40 | −18.75% |
| 单边 20 bp | 96.82% | 98.00% | −1.19 | −18.75% |
| 多等一个交易日 | 102.22% | 98.40% | +3.82 | −18.75% |
| 回看 10 个月 | 101.37% | 98.40% | +2.96 | −18.75% |
| 回看 11 个月 | 101.37% | 98.40% | +2.96 | −18.75% |
| 回看 13 个月 | 82.68% | 98.40% | −15.72 | −23.01% |
| 回看 14 个月 | 73.59% | 98.40% | −24.81 | −23.01% |

主设定下，持有对照最大回撤为 −24.51%。趋势版回撤较浅，零成本下仍少赚。若目标是降低回撤，需另定可接受的收益损失，在新的窗口与匹配风险的低仓位对照比较。五种回看期只有四条不同交易路径，10 和 11 个月的买卖日完全相同。不能从表里挑一个盈利设置回填原假设。

## 只有三天改变了延迟测试的结果

主设定从 60 次月度判断得到四笔模拟交易。2021-01-04 买入，2022-06-01 卖出，2023-05-01 回补，末日清算。持有 IVV 的收益天数为 1,025，持有对照为 1,254。去掉中间这次离场和回补，主设定与持有对照完全相同。

| 结算日 | 按下一会话切换 | 晚一天切换 | 当天晚切换路径相对主设定的财富变化 |
|---|---|---|---:|
| 2021-01-05 | 已持有 IVV | 仍持现金 | −0.7153% |
| 2022-06-02 | 已离场 | 仍持有 IVV | +1.8604% |
| 2023-05-02 | 已回补 | 仍持现金 | +1.1916% |

表中取两种持仓当日增长倍数的比值减一，单列市场与利息差。两条路径买卖次数、单边费率一致，整段相对财富中交易费用倍数抵消。三天的相对增长倍数相乘，等于两条路径期末财富之比。程序逐项核对此恒等式。另用独立的按月累计净值比值构造信号、按日对数增长累加核算，八组两臂的交易日期和持有天数一致，累计收益与最大回撤共 32 项的最大绝对差小于 `10⁻⁹` 个百分点。两套算法共享同一批原件。

**适用边界。** NAV 是会计净值，缺少历史发布时刻及当时买卖报价。这里允许按比例满仓，忽略整股、税、运维和研究开支。单边成本是假设值。该结果不能证明能以 NAV 买卖，不能充当[开盘三日预测](../../design/05-forecast/quantitative-baseline.md)或[持仓政策的可执行路径](../../design/06-portfolio/expected-return-and-risk.md)。

## 如何复跑

分别下载上文的 IVV、FRED、French 和 AQR 数据，保存为 `ivv.xls`、`sp500.csv`、`ff3.zip` 和 `aqrdata.xlsx`。下列命令从项目根目录运行，原件路径按本地位置填写。IVV 复算用 Python 标准库，AQR 工作簿读取另用 `openpyxl`。

```sh
python3 -B docs/research/market-data/verification-tools/check_trend_replication.py ivv.xls sp500.csv ff3.zip
python3 -B -m unittest discover -s docs/research/market-data/verification-tools -p 'check_*.py'
```

```python
from math import sqrt
from statistics import stdev
from openpyxl import load_workbook

sheet = load_workbook('aqrdata.xlsx', read_only=True, data_only=True)['TSMOM factors']
rows = list(sheet.values)[11:311]
assert [d.year * 12 + d.month for d, *_ in rows] == list(range(1985 * 12 + 1, 2010 * 12 + 1))
print(stdev(row[1] for row in rows) * sqrt(12))
```

| 输入 | 本次 SHA-256 |
|---|---|
| [AQR 原研究工作簿](https://www.aqr.com/-/media/AQR/Documents/Insights/Data-Sets/Time-Series-Momentum-Original-Paper-Data.xlsx) | `91bdbae6366ccb0693581b690236dc14862562a98ee83052c4f440f8b6ae0db8` |
| IVV 工作簿，持仓日 2026-12-11 | `d691733de1c5579d55321c01683b6ffb4791399660b7d4ccf745504a2da8457b` |
| FRED 日收盘 CSV | `4f0e121b0482f96065f55bfd5eda3e7dbc1b54f0e898cf1d0e8720cd46087232` |
| French ZIP 内日频 CSV，CRSP 202610 | `f163a4c7445a82739131913ef6ce4e214f314bf4f8ccd9cdf34deddfc896dab1` |
| 对齐后的日期、NAV、每份分配额与 RF | `023a29df6f0d25c0c4e725defcdcd2d58d72fbc9b50d2ad874324e8ca5d29ee0` |

数据源会滚动或修订。重取文件时核对固定片段摘要，缺预热日期时须另找同版存档。下载原件未纳入仓库。

[调研目录](../README.md) · [策略复现设计](../../design/04-research/paper-replication-and-exploration.md)
