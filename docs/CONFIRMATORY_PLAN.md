# Confirmatory plan

Written after the exploratory analysis of reference seeds 0 to 199 and before any
network below was generated or solved.

## Fixed choices

- Primary rule: among optima of the partial planner, maximise the recorded
  documentation score: sum over waves and upgraded assets of 1 / (1 + number of
  recorded flows that use the asset).
- Comparison rules: least cost, maximum spend, spend then documentation, random.
- Outcome: loss in exposure reduction against full lookahead, in points.
- Intervals: 95% percentile bootstrap over networks, 5,000 resamples, seed 9901.

## New data

- Reference generator, 12 assets, seeds 20000 to 20999 (1,000 networks).
- Families heavy_tail, shared_root and tiered (`qpay/generators.py`), 12 assets,
  seeds 20000 to 20499 each.
- The same three families at 48 assets, seeds 20000 to 20099 each.

## Hypotheses

1. The mean gap between the best and worst tie is above zero.
2. The primary rule has a lower mean loss than the least-cost rule.
3. Under the primary rule, the mean loss stays above the myopic planner's
   least-cost loss.
4. (12 assets) Recording all dependencies of the assets that differ between tied
   optima gives a lower worst-tie loss than doing so for the same number of
   randomly chosen assets (20 draws per network).

All results are reported whether or not a hypothesis holds.
