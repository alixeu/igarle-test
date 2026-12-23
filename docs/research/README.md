# 调研与证据

按[现行设计](../design/README.md)和[评审清单](../grilling/stock-trading-agent-design-review.md)查证时，先看一手来源，再核对取样日期、复算方法和适用范围。

[按研究主题核对一手原件](primary-source-index.md) · [开放问题与未核实假设（2026-12 设计重写轮）](open-questions-2026-12.md)

## 个人成本与检验能力

- [数据开销、样本量与可检出的收益差](competitive-analysis/cost-and-statistical-feasibility.md)

## 行情、身份与许可

- [供应商、授权范围和预算](market-data/data-providers-and-licensing.md)
- [指数、ETF 与普通股身份](market-data/index-and-share-class-identity.md)
- [交易日历与券商能力](market-data/broker-and-market-calendars.md)
- [哪些公开字段实际取过，怎样复算](market-data/read-only-sampling-and-reproduction.md)
- [VIX 突破与恢复线的公开历史复算](market-data/vix-state-reproduction.md)
- [五年 VIX 告警覆盖与漏报](market-data/stress-detection-2021-2025.md)
- [IVV 日期口径、波动缩放与因子对照](market-data/ivv-forecast-and-factor-controls.md)
- [IVV 月末趋势与成本、延迟及回看期复算](market-data/ivv-trend-stress-test.md)
- [订单崩溃恢复与 36 日虚拟无人演练](market-data/operations-drill-results.md)

## 技术方法

- [Carm1ne 的 Astra 量化流程、源码与取舍](technical-methods/carm1ne-quant-research.md)
- [多智能体、概率校准与防污染](technical-methods/multi-agent-systems-and-probability-calibration.md)
- [预测期限与组合方法](technical-methods/forecast-horizons-and-portfolio-methods.md)
- [小账户的收益与评分](technical-methods/small-account-performance.md)
- [券商回报、因子归因、压力和放行的一手资料](technical-methods/trading-assurance-sources.md)
