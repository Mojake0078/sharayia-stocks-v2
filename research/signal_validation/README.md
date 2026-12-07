# Do the signals survive a real test?

Research branch. Nothing here runs in the daily and nothing here is merged. The
point is to make the pipeline's claims testable, not to trade.

## 1. The indicators in `scripts/process.py` are not the indicators they are named after

Reading the code:

- `calc_rsi()` never looks at a price series. It computes
  `0.7 * (52-week position) + 30 + 1.5 * (today's % change)`, clamped to 0-100.
  That is a position-in-range score, not Wilder's RSI: no gains, no losses, no
  smoothing, no 14 periods.
- `calc_macd()` sets `ma_20 = أقرب_دعم` and `ma_50 = أقرب_مقاومة`, then
  `macd = ma_20 - ma_50` and `signal = macd * 0.9`. So the histogram is always
  `0.1 * macd`, which makes the crossover test a tautology: "bullish" simply
  means the nearest support sits above the nearest resistance.

Measured against real indicators computed from five years of Yahoo daily bars
(`compare_indicators.py`, 74 of the 82 names had enough history):

| | pipeline | real | agreement |
|---|---|---|---|
| RSI mean | 58.8 | 47.5 | correlation 0.44 |
| overbought (>=70) | 19 names | 2 names | 2 names in common |
| oversold (<=30) | 0 names | 1 name | 0 |
| uptrend | 42 names | 17 of those 42 have MA20>MA50>MA200 (40%) | |
| MACD bullish | 28 names | 47 names | 20 in common |

So the Telegram line "19 RSI overbought" in the 6 December report is not a
measurement of anything standard: on the same day, real RSI says two names are
overbought. The "44 uptrend, 0 downtrend" line is likewise an artefact: a
classification that cannot produce the word "downtrend" is not measuring trend.

## 2. Data is available, so this is fixable

Yahoo carries EGX daily bars under the `.CA` suffix: 74 of 82 names with 2+ years,
1213 bars for the large caps back to 2021-12-06, currency EGP. Median price
difference against TradingView on the same day is about 1%, but symbol mapping and
split adjustments need care (ORAS is wildly different, some tickers point at a
different instrument).

## 3. What a real test says about a real rule

`walk_forward_rule.py`: buy when real RSI(14) < 30 and price > MA200, exit when
RSI > 55 or after 10 days, entry and exit at the next close, 0.3% costs, one
position at a time, 73 names, five years.

- 562 trades, win rate 42.3%, mean +0.78% per trade, median -0.30%
- mean/sd per trade 0.08
- equal-weight buy and hold of the same names over the same window: mean +482%,
  median +317%

The active rule loses to simply holding the names. That is the useful result: a
rule that looks reasonable ("buy oversold in an uptrend") does not beat the
market it trades in, and no amount of presentation fixes that.

## 4. The bias no framework removes

The universe is today's 82 listed compliant names. Every company delisted or
suspended during the window is missing, so both the rule and the buy-and-hold
figure are biased upward. The buy-and-hold number is the more inflated of the
two. Any number produced from this universe is an upper bound, not an estimate.

## 5. What to adopt

- Indicators: compute RSI, MACD, moving averages and ATR from stored daily
  closes, not from snapshot fields. One data file a day, appended, is enough.
- Backtesting: `vectorbt` (github.com/polakowo/vectorbt) for fast parameter
  sweeps, `backtesting.py` for readable single-strategy checks, `zipline-reloaded`
  only if cross-sectional factor work is wanted. All three assume you bring your
  own clean data; none of them will tell you your universe is biased.
- Validation: walk-forward windows with a gap between train and test, and report
  the deflated Sharpe ratio (Bailey & Lopez de Prado, doi:10.3905/jpm.2014.40.5.094)
  so the number of variants tried is charged against the result. If a strategy
  only survives because fifty variants were tried, the deflated ratio says so.
- History: the daily already commits `data/df_final_complete.csv`, so the
  pipeline's own signal history starts now. In six months it can be scored
  against outcomes; until then, any claim about the score's predictive power is
  untested.
