# Strategy Lab · 公开策略实验室

**[Download the interactive page / 下载交互页面](https://github.com/LarrryLiu/StockView/raw/refs/heads/main/strategies.html)** · [Python](strategies.py) · [Tests / 测试](test_strategies.py)

Open the downloaded HTML locally. Use **English / 中文** to switch languages. Select a period, tick strategies in order, then move across the charts to inspect returns and drawdowns on the same date. **Compare separately** gives each method its own capital. The default basket averages daily net returns across the selected portfolios, including cash, then compounds. Each line represents a new stage in the basket. Turn on **Show all steps** to inspect earlier additions. Export saves the active comparison as a CSV.

下载 HTML 后在浏览器打开。右上角切换中英文。选择区间、按顺序勾选策略后，移动鼠标即可同时查看同日收益与回撤。「独立对比」给每个策略单独一份本金。默认策略篮子每天对已选组合的净收益取等权平均，再逐日复利，空仓部分按现金计算。每加入一组产生一条曲线。「显示每一步」可查看此前的每次加入。CSV 按当前模式导出。

## Full years 2010–2025 · 2010 至 2025 完整年度

| Variant / 实验 | Cumulative net / 累计净收益 | Max drawdown / 最大回撤 | Average invested / 平均仓位 |
|---|---:|---:|---:|
| V0 · Corrected baseline / 修正基准 | −7.51% | 41.60% | 51.21% |
| F1 · Quarterly report screen / 单季财报过滤 | −2.05% | 39.28% | 47.07% |
| OldGP · Technical inputs / 行情输入 | −8.16% | 35.56% | 35.00% |
| GP · Technical and financial inputs / 行情与财报输入 | −3.99% | 35.57% | 36.45% |
| F6 · Screen plus augmented GP / 财报过滤加高斯过程 | +6.08% | 29.15% | 32.39% |
| Exit · Barrier exits alone / 单独修改退出 | +15.80% | 32.38% | 43.89% |

The CSI 300 price index gained 29.48% over the same full years. Exposure varies substantially. The report-augmented GP correctly predicted 49.44% of 1,509 evaluable 20-day return signs versus 49.11% for the price-only GP. Historical comparisons share data and trading opportunities. The 2026 update is partial through August 5. The zero-log-drift first-passage filter made zero trades. Include it in a basket to model idle cash.

同期沪深 300 价格指数累计上涨 29.48%。各组持仓比例差异明显。在 1,509 个可评估的 20 日信号中，高斯过程加入财报变量后，方向命中率从 49.11% 变为 49.44%。多组研究共用历史样本和交易机会。2026 年只到 8 月 5 日。零对数漂移首次触及过滤组零成交，加入篮子相当于增加现金。

## Public experiments · 公开实验

| IDs / 编号 | Rule | 规则 |
|---|---|---|
| V0 | Reference path from an external candidate pool | 外部候选池的对照路径 |
| F1, F2 | Positive single-quarter profit and positive net assets on baseline or relaxed pool. Pass through financial firms and missing inputs. | 在基准池或放宽池要求单季净利润和净资产为正，金融企业和必要数据不足放行。 |
| ROE | Positive single-quarter parent earnings over average parent equity, with the same exceptions | 单季归母净利润除以平均归母权益，要求为正，例外同上 |
| GBM, F3 | Historical drift and frozen volatility, simulated net return above zero, alone or with F1 | 历史漂移与冻结波动率，模拟净收益为正，单独使用或叠加 F1 |
| Hit, F4, RelaxHit | Rolling volatility and zero log drift, simulated net return above zero, alone or with F1 or F2 | 滚动波动与零对数漂移，模拟净收益为正，单独使用或叠加 F1、F2 |
| OU, F5, RelaxOU | Forecast log deviation above current deviation and ADF p below 0.05, alone or with F1 or F2 | 预测对数偏离高于当前且 ADF 检验 p 小于 0.05，单独使用或叠加 F1、F2 |
| OldGP, GP, F6, RelaxGP | Positive 20-day GP stock return forecast. Original features, augmented features, or augmented with F1 or F2. Pass through during warm-up. | 20 日高斯过程收益预测为正。分别使用行情、行情加财报、后者加 F1 或 F2。预热期放行。 |
| HMM, F7, RelaxHMM | Bear probability strictly below the larger of flat and bull probabilities, alone or with F1 or F2 | 熊市概率低于震荡与牛市概率中较大者，单独使用或叠加 F1、F2 |
| Exit | Isolate the 20-day +10% / −5% exit used by the first-passage variants | 单独测试首次触及组使用的 20 日止盈 10%、止损 5% 退出 |

## Running the overlays · 运行新增策略

The viewer and the offline report work without the optional modeling packages. Install the research dependencies in an isolated environment. Pass your own ranked candidates, adjusted bars and legally sourced statements. The published daily series replay portfolios. The model module accepts external inputs for a new run. The original contributor's upstream candidate generator and licensed vendor files stay under their existing access terms.

查看器和离线网页可独立工作。在独立环境中安装研究依赖，用自备候选排名、复权行情和合法取得的财报运行新增模块。网页用已保存的每日组合收益复现净值。原贡献者的上游选股程序和数据商原表沿用既有授权范围。

```bash
python -m pip install -r requirements-research.txt
python -m pytest -q
```

```python
from strategies import visible_reports, calculate

# Quarter flows are cumulative. Monetary units are arbitrary.
# 当年累计流量，金额单位自定。
rows = [
    ("20240331", "2024-04-26", {"R_np": 5}),
    ("20240630", "2024-08-20", {"R_np": 13}),
]
public = visible_reports(rows, "2024-08-21")
print(calculate(public, "20240630")["q_R_np"])  # 8
```

Use compact quarter ends and ISO disclosure dates. Preserve every version. A publication on the signal date becomes eligible from the next trading day. Use the previous cumulative value from the same year for flows and quarter-end values for balances. Missing prerequisites yield missing results. Coverage of early revisions is uncertain. The experiment had financial records for 2,293 of 2,298 unique candidate dates and symbols.

报告期为八位数字字符串，公告日为带连字符的日期。保存历史版本，公告次交易日起可用。流量减去同年上期累计，余额取期末值，缺前期时留空。早期披露版本完整性仍待核验。实验中 2,298 个股票与信号日组合有 2,293 个取得可用财报。

For each test year, call `fit_year` on rows containing ISO date, label end dates and stock and excess return targets for 5, 10 and 20 days. Use the returned training medians and feature list at inference. Fit GBM and OU on pre-year log returns and log distance to the 20-session mean. Filter the CSI 300 prefix with the frozen three-state HMM. Use `overlays` on pre-ranked rows with a Boolean base flag, quarterly statement fields and forecast columns. Each Boolean output selects one variant. The optional signal code was cross-checked against 32,045 saved decisions. Annual summaries contain model estimates and daily portfolio returns only.

每个测试年调用 fit_year，输入信号日、标签结束日和 5、10、20 日个股及超额收益。预测沿用训练中位数和特征列表。GBM 与 OU 分别用年前对数收益和价格偏离 20 日均线的对数拟合。三状态 HMM 按当日以前的沪深 300 历史序列过滤。将含 base 布尔标记、财报字段和预测值的候选行传给 overlays，每列给出一个版本的筛选结果。公开信号代码已对照 32,045 条判断。页面提供年度模型摘要和组合收益。

Positions are capped at ten, with 10% target size each. Orders enter after the signal. A 0.33% charge applies on each side plus a sell tax of 0.10% before 28 August 2023 and 0.05% thereafter. Additional basket rebalancing costs are omitted. Historical limits and suspended days are approximated. No-trade variants and lower exposure affect comparisons. The GP uses up to 240 samples. Some fits triggered optimizer warnings. HMM fits reached the iteration limit. This is a historical simulation.

最多持有十只，单只目标仓位 10%，信号产生后交易。单边假设成本 0.33%，另计卖出印花税，2023 年 8 月 28 日前为 0.10%，之后为 0.05%。篮子额外调仓成本未计，历史限价和停牌采用近似规则。零成交和低仓位会影响比较。GP 最多使用 240 条样本，部分拟合有优化警告。HMM 达到迭代上限。结果为历史模拟。
