# 数据源与成本

第一次使用按离线设计。本人用内置的合成资料、规则和手算对照，核清一次结论为何成立或被推翻。验收时断网、不给密钥、不接账户，仍能逐项核对输入、计算、费用假设和反例，新增订阅与外部调用费均为零。合成记录始终标明出处，不计入真实样本。**IVV 的真实历史工作簿等原件未随仓库提供**，可以读历史报告，不能据此显示已在本机复算。

## 某份资料能回答什么问题

给每个「来源版本 × 上市地 × 证券类型 × 日期范围 × 用途」分别登记可得性。写清本次能取得哪些字段、谁有权使用、数据最晚覆盖到何时、取得和保留的价格、尚缺什么。一个来源可同时满足日线研究、缺盘中报价、禁止外部模型处理。

| 手里的证据 | 可以交付 | 仍缺的证据 |
|---|---|---|
| 只有产品说明、目录入口或报价 | 可行性与待询价清单 | 未取得样本，或没有对应权限，保持未接入 |
| 合法的本地原件或价格代理 | 核对披露、做指定范围的历史诊断。用净值、单场成交或普通日线时在结果旁写明口径 | 只有最终版的资料不能证明当年盘前知道什么，代理成绩与正式成绩分列 |
| 当时公开的版本有凭据 | 按历史日历重建当时的公开资料，列出可核日期和缺页 | 事后下载不能证明系统当时收到、读过或发过报告 |
| 从启用日起有连续实收、可读和查询凭据 | 在各自许可内做只读草稿、带时点的回放和影子试验 | 逐项验覆盖、延迟、读回、结算、费用与留存，才能申请对应用途 |
| 指定用途已通过验收 | 只在登记的时段、场地、标的和版本内使用 | 扩展场地、换源、改变用途或权益到期，受影响部分重验 |

按用途独立审批。仅持有公告时可做附出处的阅读草稿。合格的官方开收盘可以支持开盘研究，盘中和账户还要另取可证报价。固定 ETF 的机械政策单独核自己的数据与授权，无须先跑动态选题。这些接入均为设计目标，正式预测和券商通道尚未通过验收。

## 先取得什么，再决定是否扩面

| 用途 | 候选来源和要实取的内容 | 缺口怎样处理 |
|---|---|---|
| 动态目录和上一日量价扫描 | [Nasdaq Trader 上市文件](https://www.nasdaqtrader.com/trader.aspx?id=symboldirdefs)、[Massive 时点主档](https://massive.com/docs/rest/stocks/tickers/all-tickers)与[全市场日批](https://massive.com/docs/rest/stocks/aggregates/daily-market-summary)。核同一切面全部分页、上一完整常规会话、无交易标识、历史代码和市场 | 当日快照可从当天开始积累。缺历次目录、退市记录或必取分区时，不声称查全相应历史范围 |
| 普通股、指数与基金 | [SEC EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) 申报及附件、发行人公告、基金文件和指数提供方的调样及方法公告。OpenFIGI 辅核股类 | 关注列表只帮助排序。缺历史映射的标的只观察。指数成分、基金实仓、券商可交易名单分别取证 |
| 财报、宏观与预期 | 保留申报号、受理与原稿，另查最早发行人披露。[ALFRED](https://fred.stlouisfed.org/docs/api/fred/series_vintagedates.html) 版本配原机构发布时刻。估算意外程度还需发布前留存的同口径共识 | 仅有日期无法证明盘前可见。缺上期指引不称上调，缺共识或首个可执行报价不报可得的意外收益 |
| 价格、拆并与退市 | 下节两条官方价格路径，加交易所或发行人公告、[Databento 公司行动](https://databento.com/docs/api-reference-reference/corporate-actions)等历史版本。Norgate 可核退市与历史成员 | 按永久身份核到每个端点。缺价和失去可比性留原格，退市权益另查 |
| 盘中、尾盘和持有政策 | 历史及实时全国最佳买卖报价、两侧数量、市场状态、源时钟与接收凭据。ETF 执行另取真实调仓日的基金实仓 | 分钟线、IEX 单场价或延迟行情不能代替综合双边报价。盘中研究最多陈旧 60 秒，自动模拟委托默认 5 秒并须独立校验 |

先在一只 ETF 和一只普通股上核字段及费用，再按场地验全量。正式开盘研究须支持合格新证券进入已登记的两条路线。用空关注列表测试新发现、历史首次读取、全池冷启动与每日增量。取前 14 个日历日的原文做当期扫描。原指引、上次财报与基准公告等可比依据若早于 14 日，须在封存前另备有权使用的历史版本。缺前版时不能声称变化。按永久身份准备最近 **252 个已过终点的计划起始会话**所需价格和拆股证据。基线须有至少 **60 个**当时已结算的同口径样本，上涨与未涨都出现。波动调整另取各起点前 20 个完整会话的日收益及所需前收。上市短史可标观察，供应方漏批计覆盖缺口，不向更早日期补足好样本。

## 怎样确认一笔官方价格

正式开盘三日题取主上市地的常规开盘价 `O` 和含目标日在内第三个计划交易日的官方常规收盘价 `C₃`。直源与独立传送路径都要获准并经实取验收。两条路径传递同一交易所的发布，可以查传输或解析差异，不能据此把一项市场事实算作两份独立证据。

| 主上市地 | 直源候选 | 端点裁决 |
|---|---|---|
| Nasdaq，XNAS | [XNAS.ITCH](https://databento.com/docs/datasets/xnas-itch) | 核常规开盘和收盘交叉撮合。无撮合时查[交易所正式发布](https://www.nasdaqtrader.com/Trader.aspx?id=OpenClose) |
| NYSE，XNYS | [XNYS.PILLAR](https://databento.com/docs/datasets/xnys-pillar) | 核[常规竞价](https://www.nyse.com/trade/auctions)。无有效竞价或遇更正时追主市场发布记录 |
| NYSE Arca，ARCX | [ARCX.PILLAR](https://databento.com/docs/datasets/arcx-pillar) | 核常规竞价。适用的交易所交易产品无收盘竞价或仅有零股竞价时，按[当日官方回退规则](https://www.nyse.com/data-insights/product-innovation-nyse-arca-official-closing-price-calculation)取官方值 |

1. **定位原消息。** 用永久上市身份、主市场、交易日、盘段和开盘或收盘类型识别端点。另记发布者、传送方、通道序号、原消息位置、修订和事件时刻。开盘和收盘的成交编号即使同为零也保留两项。同一消息的重传只记一次事实。
2. **核对语义和单位。** [直源统计字段](https://databento.com/docs/schemas-and-data-formats/statistics)中的开盘、收盘类型先按具体数据集核映射。直接采用竞价须有效原价、正撮合量和正确常规场次，排除早盘、复牌竞价、指示价和无效哨兵。延迟开盘认当日被标为常规开盘的消息。数量缺失记未知并查官方发布。若当日整手为 40 股，Arca 适用产品的 39 股收盘竞价走零股分支，40 股仍须核场次和官方身份。
3. **比对独立路径。** 另取有权使用的逐笔消息和条件码。按数据集及当日适用的 [CTA 规范](https://www.ctaplan.com/tech-specs)或 [UTP 规范](https://utpplan.com/PageParts/Technical.html)核对 `Q`、`M` 等官方标记及原发布市场，覆盖无竞价、撤销、更正和替代发布。两个供应商若实际共用同一转发链，须标明共同故障点并另证独立路径。对同一有效版本有分歧时追主上市地原证，禁止取均值、用最后成交或自行模拟回退价。缺证按[结算宽限](point-in-time-and-versioning.md)处理。

验收记录逐场地列普通日、半日市、首次挂牌、跨所成交、延迟开盘、停复牌、无竞价、零股、缺数量和更正的原消息及裁决。测不到的分支标未证，不能从单只基金的成功样本推及所有普通股。

## 可核价格和仍待报价的部分

下表沿用 [2026-11-26 个人非商业数据调研](../../research/market-data/data-providers-and-licensing.md)的美元截面。标价会变化，购买前按本人身份、用途和账期重核。未购买、未核历史样本或未获许可的项目均不能当成已接入。

| 项目 | 当时记录的价格 | 对选择的限制 |
|---|---:|---|
| SEC、FRED／ALFRED、[OpenFIGI](https://www.openfigi.com/api/documentation) | 公开接口费 0 | 仍有访问、引用与逐字段使用条件。当前标识映射不能重建旧目录 |
| [Tiingo Personal](https://www.tiingo.com/about/pricing) | 每月 30 或每年 300 | 日线和 IEX 适合部分研究，官方端点和退市版本待证 |
| [Massive 股票个人档](https://massive.com/stocks) | 每月 0、29、79、199 | 开发者档每月 79，[行情权益核查](../../research/competitive-analysis/cost-and-statistical-feasibility.md)记录为延迟 15 分钟、含逐笔成交、缺逐笔报价。ETF Global 等附件另计 |
| [Alpaca 行情](https://docs.alpaca.markets/us/docs/about-market-data-api) | Basic 每月 0，Algo Trader Plus 每月 99 | Basic 实时仅 IEX，历史综合行情最近 15 分钟受限。Plus 的实时综合行情仍须核对实取样本、独立校验路径和历史留存权限 |
| [Databento](https://databento.com/pricing/equities)、独立官方路径、[Norgate](https://norgatedata.com/prices.php) | 按量、订阅或购物车核价 | 直源历史按字节或订阅，主档、全市场、独立路径和非显示许可另核。Norgate 6／12 个月金额未核，不填零 |

从 Tiingo 或 Massive Developer 选一份，再配 Basic 或 Plus，已列行情组合为每月 30–178 美元。直源小样本每月 5–30 美元、推理 15–50 美元仅为用量假设。只读约 60–160 美元、含实时综合行情约 160–260 美元是部分项目的情景估算。独立官方路径、历史报价、回补、基金历史实仓及附加许可均可能另收费。扩面依据是同一批候选实测后的[全周期账单](../12-operations/data-and-model-costs.md)。

[2026-12-01 公开取样](../../research/market-data/read-only-sampling-and-reproduction.md)核过目录、申报索引和工作簿，也遇到正文为网页的 CSV 响应。[2026-12-14 IVV 历史诊断](../../research/market-data/ivv-trend-stress-test.md)用的是发行人净值和日历代理。两次工作簿的持仓日分别为 11 月 30 日和 12 月 11 日。按报告中的原件摘要识别版本，重取相同网址得到不同内容就另记一次取样。两次结果都不能替代现场取得的官方端点、订阅许可与连续实收记录。

[证券身份与公司行动](security-identity-and-corporate-actions.md) · [数据质量与权限](data-quality-and-permissions.md) · [设计目录](../README.md)
