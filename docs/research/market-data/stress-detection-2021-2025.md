# VIX 在五年股票大跌前标记了多少次

2026 年 12 月 11 日取 Cboe VIX 日线和 FRED 发布的 S&P 500 日收盘。统一用 2018–2025 年数据，先预热，再对 2021–2025 年全部 1,255 个有可比收盘的会话逐个评分。目标是标普价格从前一个合格收盘到本次收盘下跌至少 2%。它衡量事前标记覆盖，包含隔夜和日间的共同价格变化，无法还原账户盘中可执行收益。[Cboe 原始 CSV](https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv) · [FRED 的 SP500 数据定义](https://fred.stlouisfed.org/series/SP500) · [复算代码](verification-tools/check_stress_detection.py)

沿用上一轮的 252 次收盘最高值及危机前冻结 P90 的持久规则。比较项是 VIX 收盘至少 25 点且高于此前 252 个合格收盘的 P90，只标一个后续机会。两条规则均用上一共同观测的状态，压力日当天收盘才发出的告警不能记作事前命中。两个阈值和目标是本轮诊断口径。此次使用已发布过的历史，尚需另行前瞻验证。

| 年 | 会话 | 目标大跌 | 原规则覆盖 | 高位提示覆盖 | 两者合计覆盖 | 合计标记但当日未达目标大跌 |
|---|---:|---:|---:|---:|---:|---:|
| 2021 | 252 | 5 | 2 | 0 | 2 | 67 |
| 2022 | 251 | 23 | 1 | 4 | 4 | 54 |
| 2023 | 250 | 1 | 0 | 0 | 0 | 0 |
| 2024 | 252 | 4 | 1 | 0 | 1 | 9 |
| 2025 | 250 | 7 | 3 | 4 | 4 | 27 |
| **合计** | **1,255** | **40** | **7** | **8** | **11** | **157** |

原规则标了 111 个会话，其中 7 个当天达到目标大跌，对目标大跌的覆盖率为 17.5%。并入高位提示后标记 168 个会话，覆盖率为 27.5%。最大漏报是 2025 年 4 月 3 日（−4.840%，上一个共同收盘的 VIX 为 21.51）。2022 年 9 月 13 日也漏报（−4.324%，前值 23.87）。未达大跌目标的提示可能仍反映真实高波动。五年结果足以否决把该指标当成唯一前瞻防跌机制，进一步提早减仓是否提高全成本收益尚无证据。[状态用途与限制](../../design/02-investment/market-regime-analysis.md)

## 日期对齐与复跑

Cboe 有 27 行在 FRED 被明确记为空值。对两条股票账户诊断，预热与评分都只取两源同时有收盘的日期，避免把股票无价格的日期算一次恢复会话。若 FRED 有收盘而 Cboe 缺值，或 Cboe 独有日期在 FRED 没有明确的空行，脚本拒绝比较。对齐后为 2,011 行，固定区间的 `ISO 日期,VIX,S&P500` 行摘要为 `adbb88dd4fcba6b3f7d522f8ad3a1f52ab79712c303eeba1c385016b98f03969`。真实 Point-in-Time 仍须独立核对交易日历、各自公开时刻与实收凭据。在日线事后文件中，无法证明同一天两条源同时缺日的原因。

下载时 Cboe 原件 SHA-256 为 `4977772f0f4cda6253a1416e141db2cf679bb1c95faab7380b433a28cb0eba9b`，FRED 原件为 `4f0e121b0482f96065f55bfd5eda3e7dbc1b54f0e898cf1d0e8720cd46087232`。FRED 的公开序列为滚动十年。原件追加或滚出预热区间时应核固定片段摘要，精确复跑需要同版授权原件。[FRED CSV 查询](https://fred.stlouisfed.org/graph/fredgraph.csv?id=SP500&cosd=2015-01-01&coed=2025-12-31)

```sh
work_dir=$(mktemp -d)
curl --fail --location 'https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv' -o "$work_dir/vix.csv"
curl --fail --location 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=SP500&cosd=2015-01-01&coed=2025-12-31' -o "$work_dir/sp500.csv"
python3 -B docs/research/market-data/verification-tools/check_stress_detection.py "$work_dir/vix.csv" "$work_dir/sp500.csv"
```
