# What the technical indicators are for

Written after the walk-forward test and the deflated Sharpe, on the same branch
as the indicators themselves (`feat/real-indicators`). Nothing here is merged and
nothing here is a forecast.

## The test, and its units

Five hundred and one hundred and twenty-five are **trading days**, not calendar
days. The in-sample window is 500 sessions, the out-of-sample window is 125
sessions, and the harness rolls forward 125 sessions at a time. A block therefore
covers roughly 182 to 196 calendar days, which is why the dates in the block table
look longer than 125 days.

Everything else the test holds fixed: a signal is computed at one session's close
and filled at the next session's close; the parameters are chosen only inside the
in-sample window and applied unchanged to the window that follows; costs are 0.15%
per side; positions are equal-weighted and the portfolio holds cash when nothing
fires; the baseline is equal-weight buy and hold of the same 72 names over the same
out-of-sample sessions.

## What it found

Five blocks, 2021-12-06 to 2026-12-03, 625 out-of-sample sessions:

| out-of-sample window | rule | holding | exposure |
| --- | --- | --- | --- |
| 2023-12-25 → 2024-07-08 | +2.3% | +4.5% | 18.5% |
| 2024-07-09 → 2025-01-06 | +1.6% | +39.7% | 4.0% |
| 2025-01-08 → 2025-07-21 | +1.3% | +29.4% | 3.6% |
| 2025-07-22 → 2026-01-19 | +3.1% | +44.2% | 7.4% |
| 2026-01-20 → 2026-08-02 | +0.5% | +42.9% | 3.0% |

Concatenated: the rule returns **+9.1%**, holding returns **+289%**. Sharpe 0.97
against 3.00.

The rule is in the market only 7.3% of the time, so comparing it to a fully
invested holding is unfair to holding, not to the rule. Scaled to the same
exposure, holding returns +21.1%, still more than double the rule. The rule loses
both ways.

## The finding inside the finding

The in-sample Sharpe of the winning combination is 2.1 to 2.9 in every single
block. The out-of-sample Sharpe is between 0.6 and 3.3 with no pattern across the
blocks. That gap is not bad luck and it is not noise in the usual sense. It is
what choosing the best of 48 combinations looks like from the inside: the winner
is the combination that happened to fit its window best, so its in-sample number
is a measurement of the fitting, not of the market.

The deflated Sharpe puts a number on it. Across 240 trials, the expected maximum
annualised Sharpe from pure noise is **2.09**. The rule delivered **0.97**. The
deflated Sharpe probability is **0.0499**: the winner sits at the fifth percentile
of what noise alone would produce. So there is no evidence of predictive skill
here, and the negative result cannot be read as an unlucky draw that a different
parameter set would fix. A different parameter set is the thing that produced it.

The 240 trials count every combination in every block, which overstates how
independent they are: 48 combinations on five overlapping windows are not 240
separate bets. The conclusion does not depend on that number. Counting only the
48 combinations once gives a noise hurdle of 2.04 annualised Sharpe and a
deflated probability of 0.058; counting 120 gives 1.92 and 0.081. The rule's 0.97
sits below the hurdle at every count, so the answer is the same whether the trials
are counted generously or strictly.

## Then what are these indicators for

They are descriptive, not predictive. They tell a reader where a stock sits
relative to its own recent range and its own averages. That is real information
and it is worth showing: a stock at the top of its 20-session range with RSI at
71 is a stock that has moved a long way in a short time, and a reader deciding
what to do with that is better off knowing it than not.

What they cannot do is tell anyone what happens next. Tonight's failure was not
that the numbers were unhelpful. It was that they looked like the second thing
while being neither: numbers labelled RSI and MACD that were a position in the
52-week range and a difference between two levels, presented as analysis.

The sentence the daily report will use, in the report's own language:

> المؤشرات دي بتوصف مكان السهم بالنسبة لنطاقه وأسعاره المتوسطة، مش بتتوقع اتجاهه.
> RSI 71 معناه إن السهم اتحرك كتير في وقت قصير، مش معناه إنه هينزل.

In English: these indicators describe where a stock sits against its own range
and its own averages. They do not forecast its direction. An RSI of 71 means the
stock has moved a long way in a short time; it does not mean the stock will fall.

That sentence is shippable because it is true of every number in the section. If
any future change to the section makes that sentence false, the section comes out
again.

## What would change this conclusion

- A universe without survivorship bias. Today's universe is today's listed
  compliant names, so delisted and suspended stocks are missing and every return
  here, holding far more than the rule, is biased upward. A rule tested against an
  inflated benchmark looks worse than it is; that cuts against the rule and it is
  still not enough to rescue it.
- A signal family that is not this one. This test covers an oversold entry with a
  trend filter and a momentum exit, and nothing else.
- More data. Five years on one exchange is a short sample, and the deflated Sharpe
  already accounts for the number of trials, so more trials will not help.

What will not change it: tuning these parameters again. That is the mechanism that
produced the in-sample Sharpe of 2.9 in the first place.

## What ships

- Indicators computed from real daily closes, labelled descriptive.
- No predictive claim anywhere in the report, the bot, or the Excel guide.
- This document stays in the repository next to the harness, so that the next
  person who is tempted to run the same test and call the result a discovery
  starts from the answer instead of the question.
