# igarle 产品方案

**igarle 是个人美股投资助手。** 每天先确认已有持仓、在途订单和付款期限，再从市场变化中找出值得研究的机会。主动换仓必须比保持现状更合算，风险和权限也要过关。到期退出和必要降险按独立规则处理。复盘要说明哪些方法改善了决定，哪些应该停用。

这是现行设计的唯一入口。所有能力均按目标行为描述。仓库有调查、历史诊断和本地故障材料，尚未取得正式预测、券商模拟委托或实盘资格。

## 第一次打开会发生什么

先用一份不联网的[合成案例](appendix/end-to-end-acceptance-examples.md)作决定。某家公司把全年经营利润指引下限从 90 提到 100 百万美元，上限仍是 110。中点提高 5%。没有共识原件，不能称超市场预期。开盘后再看，股价已经从昨收 100 跳到 108。若当时估计只能以 106 卖出，追价就不合算。从开盘当天算起，到第三个交易日收盘核价格预测。下次财报再核盈利假设。

这一轮可以没有任何订单。账户从未连接时显示未连接。曾连接却失联时优先展示存量和未决上界。本人只用三个工作视图。

| 现在要做什么 | 首先打开 | 看到的决定 |
|---|---|---|
| 查持仓、账户异常或接管期限 | [组合与执行台](11-experience/portfolio-and-execution-desk.md) | 哪些已成交，哪些仍可能成交，最多占多少，最迟何时必须介入 |
| 查值得读的变化和到期结果 | [今日简报](11-experience/daily-brief.md) | 哪个事实变了，为什么值得读，最强反例在哪里，何时再核 |
| 质疑一条规则或改进方法 | [研究实验室](11-experience/research-lab.md) | 有没有重复试过、反证是否可信、下一步是否值得投入 |

## 一次决定怎样走完

1. **发现。** 资料按真实可读时刻入场。事件去重后，在 ETF 和普通股两条路线合计最多十席内选题。已有持仓和在途义务另行监测。没有合格题、来源缺页和系统没跑分别报告。
2. **形成假设。** 把事实、市场预期、已经发生的价格变化、可检验机制和反例分开。三日价格题、较长期经营判断与持有政策各有时钟。
3. **预测。** 先有量化分布，AI 只能依据已核事件做有界修正。检验既看相对无 AI 基线的增量，也看替换当前方法会不会倒退。另用[独立的持仓试验](06-portfolio/opportunity-ranking.md#研究如何真正改变一笔决定)验证研究能否改变真实可行的动作。
4. **选择。** 从同一现仓和现金出发，比较每个可行整股目标的费后财富与尾部损失。逐项记录缺少依据、主动保持、目标清仓或调整至非零仓位，另列执行是否受阻。机械账户可独立运行。
5. **执行。** 每个账户同一时刻只有一个有效目标。独立风控可以否决，唯一订单出口在首次发送前再核事实。已发或可能已发沿原号追查。试验结束也要处理真实存在的持仓、余单和待结权益。
6. **学习。** 用原题核预测，用连续账核净财富。夜间在获准范围内最多挑一题验证。新方法经过反证、独立评估、前瞻比较与本人批准，才可影响未来决定。

查[逐时流程与异常分支](diagrams/README.md)或[各类记录的归属](appendix/decision-records-and-states.md)。同一项规则在多处出现时，以下按负责的决定确定主文。资格不足时只保留独立已获准的用途。

## 按模块查完整方案

| 模块 | 负责的决定 | 章节 |
|---|---|---|
| 01 产品定义 | 为什么用、愿意委托到哪一步 | [产品目标与边界](01-product/goals-and-scope.md) · [用户使用场景](01-product/use-cases.md) · [自主程度与授权](01-product/autonomy-and-authorization.md) · [产品阶段与验收](01-product/stages-and-acceptance.md) |
| 02 投资方法 | 为什么一个机会值得跟踪 | [投资理念与收益来源](02-investment/philosophy-and-return-sources.md) · [市场环境分析](02-investment/market-regime-analysis.md) · [投资机会发现](02-investment/opportunity-discovery.md) · [基本面与估值](02-investment/fundamentals-and-valuation.md) · [投资假设与生命周期](02-investment/hypotheses-and-lifecycle.md) |
| 03 数据与事实 | 当时能知道什么、能用于何处 | [数据源与成本](03-data/data-sources-and-costs.md) · [时点与版本](03-data/point-in-time-and-versioning.md) · [证券身份与公司行动](03-data/security-identity-and-corporate-actions.md) · [数据质量与权限](03-data/data-quality-and-permissions.md) |
| 04 AI 自主研究 | 怎样主动查证、复现、停止 | [研究任务与优先级](04-research/research-tasks-and-priorities.md) · [主动检索与深度调查](04-research/active-retrieval-and-investigation.md) · [论文复现与策略探索](04-research/paper-replication-and-exploration.md) · [反证与独立复核](04-research/falsification-and-independent-review.md) · [夜间自主研究](04-research/overnight-autonomous-research.md) |
| 05 预测与概率 | 怎样得出和评价一个数字 | [量化基线](05-forecast/quantitative-baseline.md) · [AI 增量判断](05-forecast/ai-incremental-judgment.md) · [多周期预测](05-forecast/multi-horizon-forecasting.md) · [分布融合与校准](05-forecast/distribution-fusion-and-calibration.md) · [预测质量评价](05-forecast/forecast-evaluation.md) |
| 06 投资决策与资产组合 | 值不值得动，动几股，持多久 | [投资机会排序](06-portfolio/opportunity-ranking.md) · [预期收益与风险](06-portfolio/expected-return-and-risk.md) · [资本分配与仓位](06-portfolio/capital-allocation-and-sizing.md) · [持有与退出](06-portfolio/holding-and-exits.md) · [现金与机会成本](06-portfolio/cash-and-opportunity-cost.md) |
| 07 独立风险管理 | 哪些动作必须否决 | [硬性风险约束](07-risk/hard-risk-constraints.md) · [组合敞口与尾部风险](07-risk/portfolio-exposure-and-tail-risk.md) · [极端行情与压力测试](07-risk/extreme-regimes-and-stress-testing.md) · [无人值守与授权边界](07-risk/unattended-and-authorization-bounds.md) |
| 08 交易与账户 | 发了什么、还有什么责任、账是否对得上 | [账户状态与资金](08-execution/account-state-and-funds.md) · [委托执行与对账](08-execution/orders-and-reconciliation.md) · [故障恢复](08-execution/failure-recovery.md) · [收益核算与归因](08-execution/performance-and-attribution.md) |
| 09 实验与验证 | 什么证据足以改变决定 | [历史回放](09-validation/historical-replay.md) · [回测与成交假设](09-validation/backtesting-and-fill-assumptions.md) · [防止数据泄漏](09-validation/leakage-prevention.md) · [统计检验与样本要求](09-validation/statistical-tests-and-sample-requirements.md) · [前瞻影子与模拟验证](09-validation/forward-shadow-and-paper-validation.md) |
| 10 长期学习进化 | 哪些经验保留，何时停用和回退 | [记忆与经验](10-evolution/memory-and-experience.md) · [错误分类与归因](10-evolution/error-classification-and-attribution.md) · [策略发现与淘汰](10-evolution/strategy-discovery-and-retirement.md) · [研究方向与资源调整](10-evolution/research-direction-and-resource-allocation.md) · [版本发布与回退](10-evolution/releases-and-rollback.md) |
| 11 产品交互 | 本人如何查看、确认、接手 | [今日简报](11-experience/daily-brief.md) · [组合与执行台](11-experience/portfolio-and-execution-desk.md) · [研究实验室](11-experience/research-lab.md) · [通知与人工接管](11-experience/notifications-and-human-takeover.md) |
| 12 运行与维护 | 怎样守住资源、成本、审计和退役责任 | [调度与资源预算](12-operations/scheduling-and-resource-budgets.md) · [可观测性与审计](12-operations/observability-and-audit.md) · [数据与模型成本](12-operations/data-and-model-costs.md) · [备份与关停](12-operations/backup-and-shutdown.md) |

## 交付次序与现实边界

默认关闭付费、外发、账户写入与长期后台运行。先用离线样例核对决定，再用同等难度和质量的任务检验能否为本人节时。之后可单独推进只读简报、发现和预测，或选择固定一只普通 1× ETF 做只读政策影子。受控 Alpaca Paper 试验最多一次合格买入尝试，新增时须保证持有加可能成交的买入不超过一股。发生拆股后保留全部权益并按[独立退出权限](07-risk/hard-risk-constraints.md#首次新增与被动增加股数)处理。常规自动、实盘、扩资和长期无人运行都须另验。首期无需承担[专项与进阶能力](appendix/specialized-and-advanced-capabilities.md)的成本。

[参数怎么定](appendix/parameters-and-evidence-bounds.md) · [新方案的反例检查](appendix/decision-counterexamples.md) · [一手来源](../research/primary-source-index.md) · [IVV 历史诊断](../research/market-data/ivv-trend-stress-test.md) · [设计评审清单](../grilling/stock-trading-agent-design-review.md)
