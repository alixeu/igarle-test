# 单 ETF Alpaca Paper 的交易与风险验证依据

一笔 10 股买单收到撤单请求的 HTTP 204 时，仍需查清究竟成交了几股，才能释放余款。个人美股 Paper 试点可在隔离算例中用这个现场验证委托状态和对账。多股输入只用于模拟故障，新版首次受控买入限一股。实盘能以什么价格成交多少股，需要另外的流动性证据。[项目的委托与对账设计](../../design/08-execution/orders-and-reconciliation.md)

## 从原单号追到最终成交

| 来源与实际访问日 | 原文定位与可引用事实 | 单 ETF 试点的设计选择 | 证据边界 |
|---|---|---|---|
| **原单查询** · Alpaca · 2026-12-10 · [Get Order by Client Order ID](https://docs.alpaca.markets/us/reference/getorderbyclientorderid) | `GET /v2/orders:by_client_order_id` 的 Query Params 要求 `client_order_id`。Response 200 返回与该号匹配的订单，订单对象含券商 `id`。 | 首次发送前，把本次意图和唯一的 `client_order_id` 一起落盘。提交超时后按原号查，找到后关联券商 `id`，供后续查单和撤单。 | 单次查无只能记为待核。此页只定义查询，未给出下单重试的幂等保证或订单可查的最长延迟。 |
| **逐笔成交** · Alpaca · 2026-12-10 · [Websocket Streaming](https://docs.alpaca.markets/us/docs/websocket-streaming#common-events) | Common Events 中，`partial_fill` 和 `fill` 的 `qty`、`price`、`timestamp` 属于本次成交，整单累计量另见 `order.filled_qty`。`canceled` 表示撤单已处理，Less Common Events 另列撤单被拒的 `order_cancel_rejected`。 | 按原单归集，按可核对的券商成交标识去重，以逐笔股数之和核对累计量。差额保留待核，再查券商成交活动、持仓和现金。 | 累计股数无法反推出每笔价格与时刻。单条推送也无法证明收齐了全部成交或对平了现金。 |
| **撤单回执** · Alpaca · 2026-12-10 · [Delete Order by ID](https://docs.alpaca.markets/us/reference/deleteorderbyorderid-1) | `DELETE /v2/orders/{order_id}` 的 Responses 将 204 定义为撤单请求获受理，422 表示原单当前不可撤。 | 收到 204 或 422 后继续跟踪原单。在终态、累计成交、逐笔和账户余额对齐后，才释放已核清的未成交余量。 | 两个 HTTP 状态码本身都无法确定最终成交量。仅据 422 也无法认定原单已全部成交。 |
| **模拟撮合** · Alpaca · 2026-12-10 · [Paper Trading](https://docs.alpaca.markets/us/docs/paper-trading#rules-and-assumptions) | Rules and Assumptions 写明按当前全国最优买卖报价（NBBO）模拟撮合，且 “Your order quantity is not checked against the NBBO quantities”。Paper vs Live 列出未模拟的市场冲击、延迟滑点、非立即可成交限价单的排队位置、监管费和分红。 | 用 Paper 成交核验委托状态和记账。容量评估另取有来源的报价量与价差，并保留部分成交或零成交的路径。收益归因单独核对费用和分红。 | 一笔 Paper 限价单全部成交，无法证明实盘同价有相同深度、排队机会或费后收益。 |

**可复算的对账用例。** 假设委托 10 股，已收到 4 股成交。撤单返回 204，随后原单报 `canceled`、累计成交 6 股。此时逐笔账还差 2 股。补齐这 2 股的成交并对平账户后，入账的持仓增量是 6 股，可释放的是未成交 4 股的预留。这里的数量是验收输入，未取自账户。

## 归因、流动性压力与版本放行

| 来源与实际访问日 | 原文定位与可引用事实 | 单 ETF 试点的设计选择 | 证据边界 |
|---|---|---|---|
| **日频因子** · Kenneth R. French 数据库 · 2026-12-10 · [Description of Fama/French Factors](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/f-f_factors.html) · [官方日频 CSV 压缩包](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip) | Construction 定义美国股票市场超额收益、规模因子 SMB 和价值因子 HML。日频 CSV 在交易日之后依次给出 `Mkt-RF,SMB,HML,RF`，其中 RF 是无风险收益。文件头标记 CRSP 版本为 `202610`。 | 按交易日对齐、统一收益单位，以 ETF 含分红日收益减 RF 为因变量，以三个因子为解释变量做事后暴露归因。保存实际使用的因子版本。 | 文件头给出数据库版本，不能据此判断历史某天盘前可获得哪些数值。拟合得到的暴露或截距也不足以证明择时能力。 |
| **流动性压力** · 欧洲证券和市场管理局（ESMA）· 2026-12-10 · [Guidelines on liquidity stress testing in UCITS and AIFs](https://www.esma.europa.eu/sites/default/files/library/esma34-39-897_guidelines_on_liquidity_stress_testing_in_ucits_and_aifs_en.pdf#page=15) | V.1.8 第 31 段要求兼用历史与假设情景。V.1.11 第 43–45 段把变现时间和成本列为两种主要度量，并列举压力下价差扩大、变现时间延长。可按段号或 PDF 第 13、15 页复核。 | 对同一笔 ETF 限价减仓，同时检查历史压力日和假设的价差扩大、可成交量缩减。到退出截止时记录已成股数、成本和仍持有的股数，零成交也保留。 | 指引适用于欧盟相关基金管理人等主体。它提供压力设计方法，无法给出个人美股账户的义务、该 ETF 的压力幅度或情景概率。 |
| **共同依赖故障** · Google SRE Workbook · 2026-12-10 · [Canarying Releases，第 16 章](https://sre.google/workbook/canarying-releases/#dependencies-and-isolation) | Dependencies and Isolation 指出候选版本与对照可能共用后端或网络，以致两组指标同时变化。作者要求同时观察绝对指标，原文为 “It is important to also use absolute measures”。 | 候选版本只读处理同一 ETF 的输入，由已授权版本独占 Paper 发单。若共用行情停更，即使两组输出相同，也按报价新鲜度暂停新增风险和版本放行，继续对原单查账。 | 两组一致无法排除共同故障。Google 的做法支持软件放行检查，ETF 的报价时限、可放行样本量和策略收益都须另证。 |

## 本次如何复核

2026-12-10 以未登录的 HTTPS GET 读取表中发布者的网页、PDF 与 ZIP。Alpaca 两个 REST 接口只读取参考页及其公开 OpenAPI 定义。ESMA 按 PDF 段号抽取正文，French ZIP 在内存解压核对列名和文件头。包内 `F-F_Research_Data_Factors_daily.csv` 原始字节的 SHA-256 为 `f163a4c7445a82739131913ef6ce4e214f314bf4f8ccd9cdf34deddfc896dab1`。该值标识本次读到的版本，可用于辨认后续更新。
