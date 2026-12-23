# Carm1ne 怎样用 GPT-6.3 Astra 做量化研究

核查日期为 2026-12-14。[@carm1nee](https://x.com/carm1nee) 公开了按论文复现策略的提示词、策略脚本和部分回测图。**最值得借鉴的是把推翻策略写成任务，并保留失败结果。** 公开材料不足以证明整套流程已跑通或实盘盈利。下文核对原帖与固定版本源码，未运行外部仓库代码。igarle 另做了[单只 IVV 历史诊断](../market-data/ivv-trend-stress-test.md)。

## 本人发帖顺序

| 时间（2026 年，UTC） | 原件与证据范围 |
| --- | --- |
| [12-11 23:47](https://x.com/carm1nee/status/2131536268014276755) | 链接到 [Carm1ne6/quant-strategies](https://github.com/Carm1ne6/quant-strategies)，未附收益记录。 |
| [12-12 14:33 · 主文](https://x.com/carm1nee/status/2131759294018187717) | 给出六项研究任务和第七项组合任务。前五项是时间序列动量、低贝塔多空、统计套利、WorldQuant 因子和方差风险溢价。第六项参照[美联储主席语气研究](https://www.aeaweb.org/articles?id=10.1257/aer.20220129)，比较音频与文字评分的解释力。文中 12 月 11 日的持仓和预测属于作者自述。 |
| [12-12 20:13 · 六页图文](https://x.com/carm1nee/status/2131844895161659800) | 引用主文，列出前五项的代码目录和 [Alphalens](https://github.com/quantopian/alphalens)、[Codex](https://github.com/openai/codex)、[magic-trace](https://github.com/janestreet/magic-trace)。第 3 页自述首夜测了 10 个因子，仅 #53 的信息系数 t 值超过 2，仍待复核。第 5、6 页附研究与复核提示词。 |
| [12-14 01:57 · 八页图文](https://x.com/carm1nee/status/2132293856729178400) | 再次引用主文。第 3 页算换手成本，第 6 页的“635 选 9”明确标为合成市场演示，第 7 页比较 24,960 组趋势回测，作者也承认相邻参数的试验彼此相关。 |

后两条是作者本人的引用帖。公开可见的评论中未核实到作者另发的补充回复。

## 长文的流程与公开代码差在哪

[主文第 2 至 5 节](https://x.com/carm1nee/status/2131759294018187717)要求每晚只研究一篇论文。Astra 逐条引用规则，复制策略到 `research/`，先回测，再改参数、加倍成本、延迟成交，最后只看一次最近 24 个月。通过条件包括全期月均收益的 t 值大于 2、留出期扣费后为正、成本加倍仍为正、四个相邻参数至少保留一半夏普比率。结果写进日志并开 PR，由 Grok Bot 独立复算。至少三项通过且复核同意后才按波动率倒数配权，用四分之一凯利控制仓位。

| 核对项 | [公开版本 `0338f66`](https://github.com/Carm1ne6/quant-strategies/tree/0338f66b88e6244a773ae98d2e17332cb0e8c92e) 能确认什么 |
| --- | --- |
| 夜间运行 | [night.sh](https://github.com/Carm1ne6/quant-strategies/blob/0338f66b88e6244a773ae98d2e17332cb0e8c92e/astra/night.sh#L15-L33) 默认 `xhigh`，Persistent 需另开。[夜间提示词](https://github.com/Carm1ne6/quant-strategies/blob/0338f66b88e6244a773ae98d2e17332cb0e8c92e/astra/night.md#L9-L28)批量跑数据与策略，缺样本外结果不得通过，最终写模拟组合备忘录。[文件树](https://api.github.com/repos/Carm1ne6/quant-strategies/git/trees/0338f66b88e6244a773ae98d2e17332cb0e8c92e?recursive=1)未见 `RESEARCH.md`、语音实验、研究日志或券商桥接脚本。 |
| 成本与成交 | 长文单边手续费、滑点各 5 基点。[命令行默认](https://github.com/Carm1ne6/quant-strategies/blob/0338f66b88e6244a773ae98d2e17332cb0e8c92e/strategies/_lib/cli.py#L4-L11)合计 5 基点。[回测器](https://github.com/Carm1ne6/quant-strategies/blob/0338f66b88e6244a773ae98d2e17332cb0e8c92e/strategies/_lib/bt.py#L1-L5)假设用当日收盘数据决定权重并按该收盘价成交，次日起计收益，恰是主文要求复查的时点。 |
| 数据与仓位 | [AQR 研究](https://www.aqr.com/Insights/Research/Journal-Article/Time-Series-Momentum)覆盖 58 个期货及远期合约，[脚本](https://github.com/Carm1ne6/quant-strategies/blob/0338f66b88e6244a773ae98d2e17332cb0e8c92e/strategies/aqr-tsmom/SKILL.md#L19-L29)改用 16 只 ETF 的总收益。主文允许组合总敞口最高 1.5 倍，[仓库规则](https://github.com/Carm1ne6/quant-strategies/blob/0338f66b88e6244a773ae98d2e17332cb0e8c92e/AGENTS.md#L82-L93)禁止杠杆和实盘下单。 |

**按图复算换手成本。** [八页图文第 3 页](https://x.com/carm1nee/status/2132293856729178400/photo/3)给出 Alpha #53 的日均多空收益差 15.2 基点、日成交额约为本金 3.2 倍。单边盈亏平衡成本约 `15.2 / 3.2 = 4.75` 基点。按每笔 5 基点计，扣费后约为 `15.2 − 3.2 × 5 = −0.8` 基点/日。这里沿用图中的取整与多空资金口径，只复算算术。[论文附录 A.1 的 #53](https://arxiv.org/pdf/1601.00991)与[仓库公式](https://github.com/Carm1ne6/quant-strategies/blob/0338f66b88e6244a773ae98d2e17332cb0e8c92e/strategies/worldquant-101-alphas/_formulas.py#L61)相符。作者图表用 79 只股票、491 个交易日。[仓库默认](https://github.com/Carm1ne6/quant-strategies/blob/0338f66b88e6244a773ae98d2e17332cb0e8c92e/strategies/worldquant-101-alphas/run.py#L26-L53)用 65 只股票，算近 252 日的秩相关，无法凭默认输出核实图中的收益差和换手。

**核查判断。** 主文第 7 个提示词要求两策略相关性超过 0.6 时保留留出期表现较好者，随后又用同一段数据检验组合。留出期已经参与选策略，组合成绩不能当作独立样本外验证。[主文第 4 节](https://x.com/carm1nee/status/2131759294018187717)

## 对 igarle 的取舍

现有设计已处理[时点可见性](../../design/03-data/point-in-time-and-versioning.md)、[独立评分与版本回归](../../design/10-evolution/releases-and-rollback.md)和[分级放行](../../design/01-product/stages-and-acceptance.md)。新增的[策略复现](../../design/04-research/paper-replication-and-exploration.md)把这些能力串成一次可交付的实验。首期保留盘前单 Agent，先用程序核算，再按需要让另一模型提反例。没有证据要求绑定 Astra 与 Grok，也没有足够依据按固定周数升级资金。

| 原文任务 | 对本项目的价值与限制 |
|---|---|
| 时间序列动量 | 可用既有 IVV 原件核对一条月度规则。实测收益差受少数换仓日支配，故报告同时列不同动作与持仓区间。月度规则仍停留在研究区 |
| 方差风险溢价 | 可沿用 VIX 与日线做第二项研究。作者[源码](https://github.com/Carm1ne6/quant-strategies/blob/0338f66b88e6244a773ae98d2e17332cb0e8c92e/strategies/bollerslev-variance-risk-premium/strategy.py#L1-L9)已说明日线替代高频已实现方差，SPY／现金是自拟交易规则。须检验相对已有波动信号的增量，不能把 21 日结果移作三日分数 |
| 低贝塔、统计套利、WorldQuant | 借鉴同业对照、扣除共同暴露和换手成本。缺做空、融资、历史成分及退市路径时，多空价差不能当作个人账户可得利润。[固定股票池](https://github.com/Carm1ne6/quant-strategies/blob/0338f66b88e6244a773ae98d2e17332cb0e8c92e/strategies/_lib/universes.py#L1-L17)也注明幸存者偏差 |
| 美联储主席语气 | 可借鉴文本与音频对照、重复评分和打乱音频标签。原帖从会议前一日收盘计价，含听到发言以前的行情。衡量可交易增量须从音频可得、评分完成以后的可执行时点重算。暂不进入盘前流程 |

[调研目录](../README.md) · [设计目录](../../design/README.md)
