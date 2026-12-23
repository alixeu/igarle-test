# 待验证的投资假设（2026-12）

以下三项来自 2026-12-16 的设计审查，均未核实。若启动试验，按[模型、实验与个人收益评审题](../grilling/questions/02-research.md)预先登记对照与停止条件，样本要求见[统计检验](../design/09-validation/statistical-tests-and-sample-requirements.md)。

| 待验证的问题 | 如何检验 |
|---|---|
| 2020 年后，财报后漂移还能产生多头净收益吗？ | 分开统计大、小市值股票，从实际可交易的时点起算，扣除交易成本。见[预测期限](../design/05-forecast/multi-horizon-forecasting.md)。 |
| 模型解读财报能否改善预测？ | 在相同信息截止时间下，配对比较模型修正前后的评分，另列分析师和机器学习基线。见[增量判断](../design/05-forecast/ai-incremental-judgment.md)。 |
| 波动目标与质量倾斜各自还有多少增益？ | 分别对照固定仓位与单只宽基，跟踪样本外表现。[波动管理组合](https://www.nber.org/papers/w22208)与[已发表因子的收益衰减](https://doi.org/10.1111/jofi.12365)无法确定单条策略的寿命。 |

[调研目录](README.md)
