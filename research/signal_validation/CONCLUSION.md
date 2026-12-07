# What the technical indicators are for

The technical section of the daily report was not technical analysis. "RSI" was
0.7 × the position between the 52-week low and high, plus 30, plus 1.5 × the day's
percent change: no gains, no losses, no smoothing, no 14 periods. "MACD" was the
nearest support minus the nearest resistance, with its signal line set to 0.9 × the
same number, so the histogram was always 0.1 × MACD and the crossover test was a
tautology. "Uptrend" could not produce the word downtrend. Those numbers have been
taken out.

What replaced them is computed from a stored daily close series: five years of bars
per stock, standard definitions of RSI, MACD, the 20/50/200-day averages, ATR and
Stochastic. Seventy-three of the eighty-one names have a series and get real values;
the other eight are blank and marked بيانات غير كافية rather than filled with
anything. Support and resistance are the lowest low and highest high of the last
twenty sessions, or blank. A name is refused outright when its price series
disagrees with our own price by more than 10%, which is how the wrong instrument
behind a ticker gets caught.

The out-of-sample test says the rule built on these indicators does not beat
holding. Over 625 out-of-sample sessions from 2023-12 to 2026-08 the rule returned
+9.1% and equal-weight buy and hold returned +289%, with Sharpe 0.97 against 3.00;
five hundred and one hundred and twenty-five are trading days, so a block spans
roughly 182 to 196 calendar days. The rule is in the market only 7.3% of the time,
so comparing it to a fully invested holding is unfair to holding, not to the rule.
Scaled to the same exposure, holding returns +21.1%, still more than double the
rule. The rule loses both ways. The winner's in-sample Sharpe was 2.1 to 2.9 in
every block while its out-of-sample Sharpe wandered between 0.6 and 3.3 with no
pattern, which is what choosing the best of 48 combinations looks like from the
inside: that number measures the fitting, not the market. The deflated Sharpe puts
the noise hurdle at 2.09 annualised for 240 trials, 2.04 for 48 and 1.92 for 120,
against the rule's 0.97, so the answer is the same however the trials are counted.
And the returns are dominated by a handful of extreme days, skew −1.7 and kurtosis
44, so the mean daily return is not a stable quantity and 0.97 over 625 sessions is
not an estimate of anything.

So the indicators are descriptive, not predictive. They place a stock against its
own recent range and its own averages, which is real information, and they do not
forecast. The report says exactly that, in its own language: المؤشرات دي بتوصف مكان
السهم بالنسبة لنطاقه وأسعاره المتوسطة، مش بتتوقع اتجاهه — RSI 71 معناه إن السهم
اتحرك كتير في وقت قصير، مش معناه إنه هينزل. The section ships because that sentence
is true of every number in it, and it will not claim anything more: no target, no
direction, no "buy" or "sell" attached to an indicator. If a future change makes the
sentence false, the section comes out again.
