# Strategy: sprint-rotation

Deterministic momentum-rotation paper bot on the 1h universe: ranks symbols by
a 6-bar momentum score and keeps long-only, equal-weight exposure in the
strongest names. No shorts, no leverage, no random or clock reads (identical
bar stream in -> identical order stream out).

## Parameters
- `LOOKBACK = 6` — bars over which momentum is measured.
- `TREND_WIN = 14` — minimum history a symbol needs to be tradeable.
- `POS_BUDGET = 5` — max concurrent positions.
- `SLICE = 20` — percent of live equity aimed at each fresh buy.
- `SLIPPAGE_BPS = 150` — slippage bound on every order.
- `MIN_MOM = 1_000` — a momentum ratio (x100000) of 1.001 that counts as up.

## Behaviour
- Never trade during warm-up.
- Each scored bar: liquidate any held symbol whose latest momentum has turned
  below `MIN_MOM`, then rotate into the highest-momentum names not yet held,
  sized to the weight cap and the `min_notional_quote_units` floor.
- `POS_BUDGET` diversification keeps any single adverse bar small, keeping the
  max drawdown under the 25% guardrail.
- Participation entry: beating buy-and-hold is hard for a rotation system, so
  the goal is a clean, deterministic, safe action log that meets every
  guardrail.
