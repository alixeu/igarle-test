# VIX 压力告警与恢复线的历史复算

2026 年 12 月 10 日从 Cboe 下载日线 CSV。用 2018-01-01 至 2020-03-31 的 565 条收盘观测预热和回放。选择已知压力期 2020 年 3 月和普通对照月 2019 年 4 月，检验[市况合同中的一条影子规则](../../design/02-investment/market-regime-analysis.md)。本例依据事后取得的同一版文件，只有日期，没有当时系统的接收凭据。[Cboe 历史数据页](https://www.cboe.com/tradable_products/vix/vix_historical_data/) · [实际 CSV](https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv)

每次先取此前 252 个观测的最高值，再与本次收盘严格比较。首次超过时进入限制状态，冻结这 252 个观测的第 90 百分位。两个连续合格收盘不高于冻结恢复线才解除这一指标的限制，反弹或已知缺会话会打断计数。同一限制期间再次突破只记观察，恢复线不随新高上移。某日收盘形成的状态最早只能供收盘公开以后的机会使用。此历史样本按文件中的有效观测推进，正式资格还要核交易日历、源版本、权益和实收水位。

| 已知历史窗口 | 收盘观测 | 严格超过此前 252 个观测最高值 | 收盘后仍受该指标限制的观测 |
|---|---:|---:|---:|
| 2019 年 4 月 | 21 | 0 | 0 |
| 2020 年 3 月 | 22 | 4 | 22 |

2020 年这段限制从 2 月 24 日开始，冻结恢复线为 **18.23**。3 月 6、9、12、16 日的收盘分别为 41.94、54.46、75.47、82.69。3 月 17、18 日降至 75.91、76.45，都低于新的 252 日高点，却仍远高于危机前的恢复线。若把连续两日没有创新高当成解锁，这个案例将会在压力仍高时重新开放。四次突破属于同一段压力。未据此估计黑天鹅命中率、择时盈亏或组合最坏损失。

## 数据版本与复查

源文件 475,777 字节，本次 SHA-256 为 `463b7ccff0ecf898643dcf373bdeb6322a317b1f4411c43e4ac72e964af9c501`。日更文件会追加，用 UTF-8 的「ISO 日期,十进制收盘值」逐行归一化（含末行换行），上述固定历史片段的摘要为 `3f87f66acd71f8399993ffa9cc2f48fe7425d7edcf3351c6b727053e65487547`。代码遇重复日期、非有限值或非正价格会拒收。命令从项目根目录运行。[复算及故障边界用例](verification-tools/check_risk_contracts.py)

```sh
curl --fail --location 'https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv' --output /tmp/igarle-vix-history.csv
python3 -B docs/research/market-data/verification-tools/check_risk_contracts.py --vix-csv /tmp/igarle-vix-history.csv
python3 -B -m unittest discover -s docs/research/market-data/verification-tools -p 'check_*py' -v
```
