# Technical Indicators — Investor Primer

This primer covers the four indicators used in FinStock: RSI, MACD,
Bollinger Bands, and Moving Averages. It is educational material, not
investment advice.

## Relative Strength Index (RSI)

The Relative Strength Index is a momentum oscillator developed by J. Welles
Wilder Jr. It measures the speed and magnitude of recent price changes on a
scale from 0 to 100. The most common period is 14 trading days (RSI-14).

Traditional interpretation:
- RSI above 70 is often labeled "overbought" — recent gains have been
  unusually strong, and a pause or pullback may follow.
- RSI below 30 is often labeled "oversold" — recent losses have been
  unusually steep.

Important caveats:
- RSI is descriptive, not predictive. An "overbought" reading can persist
  for weeks during a strong trend.
- Divergences (price making a new high while RSI does not) are a more
  reliable signal than threshold breaches alone, but still not deterministic.
- RSI behaves differently in trending vs. range-bound markets.

## Moving Average Convergence Divergence (MACD)

MACD is a trend-following momentum indicator that shows the relationship
between two exponential moving averages (EMAs) of price.

Components:
- **MACD line** = 12-period EMA minus 26-period EMA.
- **Signal line** = 9-period EMA of the MACD line.
- **Histogram** = MACD line minus signal line.

Common interpretations:
- MACD crossing above its signal line is sometimes treated as a bullish
  shift in momentum.
- MACD crossing below its signal line is treated as a bearish shift.
- Histogram expansion/contraction shows whether momentum is accelerating or
  decelerating.

Again, these are descriptive heuristics, not guarantees.

## Bollinger Bands

Developed by John Bollinger, Bollinger Bands consist of:
- A middle band: typically a 20-period simple moving average (SMA).
- An upper band: middle band + 2 standard deviations of price.
- A lower band: middle band − 2 standard deviations.

The bands widen when volatility rises and contract when volatility falls
(the "squeeze"). Prices touching the upper band do not automatically mean
"sell" and prices at the lower band do not automatically mean "buy" —
in a strong trend, price can "walk the band" for extended periods.

## Simple Moving Averages (SMA-50, SMA-200)

A simple moving average is the unweighted mean of closing prices over N
periods.

- **SMA-50:** medium-term trend reference, commonly used by swing traders.
- **SMA-200:** long-term trend reference. Price above the 200-SMA is
  generally considered a long-term uptrend; below, a long-term downtrend.

The "golden cross" (50-SMA crossing above 200-SMA) and "death cross"
(50-SMA crossing below 200-SMA) are widely-watched signals, though
historical performance varies.

## How FinStock uses these

FinStock computes each of the above from yfinance daily bars using the
`pandas-ta-classic` library. Values are reported as point-in-time numbers.
No buy/sell call is produced.
