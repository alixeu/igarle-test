# IVV 的日期口径与风险暴露对照

2026 年 12 月 11 日重取 iShares 发行人工作簿、Kenneth R. French 日频因子和 FRED 股票指数收盘。工作簿持仓日为 2026 年 12 月 9 日。原件私用，本报告记录汇总、口径和下载件摘要。[iShares IVV 产品页](https://www.ishares.com/us/products/239726/ishares-core-sp-500-etf) · [French 日频因子](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/f-f_factors.html) · [复算代码](verification-tools/check_ivv_diagnostics.py)

## 波动缩放诊断

重取的工作簿复现上一轮 2026 年 9–11 月的 61 个成熟起点，经验 CRPS 99.7792 bp，波动缩放 CRPS 96.0020 bp，差 3.7773 bp。两项都只使用基金 NAV。该季度 11 月的改善为 12.6696 bp，9 月和 10 月各低于 0.07 bp。[初次取样](read-only-sampling-and-reproduction.md)

五年扩展窗口发现两条基金净值日期不能当成股票交易会话。发行人对 2024 年 3 月 29 日及 3 月 31 日都给出 NAV 526.051078，前者在 FRED 为空，后者是周日。原脚本按发行人观察推进，直接套用会给 2024 年增加两次起点，并改变附近的三日窗。以 FRED 有收盘的日期做本次股票日历诊断，2021–2025 年共 1,255 个起点、1,253 个成熟样本，CRPS 从 98.3308 bp 降至 96.0084 bp，改善 **2.3224 bp**。不对齐时会记录 1,255 个已成熟起点、改善 2.3337 bp。诊断保留原 NAV 复算，正式回放另用主交易所日历、官方价格和当场发布证据。

| 起点按年归属 | 有合格终点的起点 | 波动缩放的 CRPS 改善（bp） |
|---|---:|---:|
| 2021 | 252 | 2.5395 |
| 2022 | 251 | 2.2513 |
| 2023 | 250 | 2.7819 |
| 2024 | 252 | 0.5987 |
| 2025 | 248 | 3.4621 |

五年只用于两种无 AI、按时间推进的 NAV 预测比较。缩放保留上涨样本占比，改善来自收益分布幅度。表中数值有重叠题窗，未用于主交易所预测放行，也未换算为到账收益。

## 同一份 IVV 收益剥离风险以后

用股票日历对齐净值和发行人除息日，在已有 NAV 的日子算 `(当日 NAV + 当日每份分配额) ÷ 前一 NAV − 1`。两个工作表对 2021–2025 年全部 20 次分配额一致。以 2021–2023 年 753 日拟合含截距的市场单因子和 Fama–French 三因子模型。只用冻结的暴露扣除 2024–2025 年 502 日的实现因子收益。扣除无风险收益之后再扣因子。20 日移动块有放回抽样 10,000 次，95% 区间以该次冻结的暴露为条件，两模型共用日期块。训练估计不确定性和多重检验未计入此诊断。

| 归因口径 | 市场 Beta | 2024–2025 年现金利率以上的日均收益（bp） | 再扣因子后的日均残余（bp） | 条件 95% 区间（bp） |
|---|---:|---:|---:|---:|
| 只扣市场 | 0.94602 | +6.2183 | +0.1898 | [−0.5492, +0.7412] |
| 市场、规模、价值 | 0.98468 | +6.2183 | −0.5310 | [−1.0645, −0.0082] |

同一个可投基准的残余会因因子组而变，故项目账户需登记主归因模型、替代模型、净成本及合格对照。IVV 诊断使用发行人会计净值、除息额和事后因子版本，全套交易实施、税务与运营成本仍待核。项目的自身账户 Alpha 仍无估计。[账户 Alpha 设计](../../design/08-execution/performance-and-attribution.md#风险调整与过程复盘)

## 下载件与复跑

iShares 工作簿的 SHA-256 为 `428e7acd1147e2a6515264f2da619ba7f6cc55dfa2437efc074f9c0942515731`。French ZIP 内 CSV 使用 CRSP 202610 版，SHA-256 为 `f163a4c7445a82739131913ef6ce4e214f314bf4f8ccd9cdf34deddfc896dab1`。FRED 文件沿同次压力评估的版本。复算因子回归使用 NumPy，其余使用 Python 3.12 标准库。[发行人工作簿入口](https://www.blackrock.com/varnish-api/blk-one01-product-data/product-data/api/v1/get-fund-document?appType=PRODUCT_PAGE&appSubType=ISHARES&targetSite=us-ishares&locale=en_US&portfolioId=239726&component=fundDownload&userType=individual) · [French 官方因子 ZIP](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip) · [FRED 版本记录](stress-detection-2021-2025.md)

```sh
python3 -B docs/research/market-data/verification-tools/check_ivv_diagnostics.py ivv.xls sp500.csv ff3.zip
```
