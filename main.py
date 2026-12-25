"""Momentum-rotation paper bot for make.fun's Solana 1H Bar Paper Sprint.

Strategy "sprint-rotation": instead of one crossover per symbol it ranks the
whole 1h universe on a 6-bar momentum score and rotates long-only, equal-weight
exposure into the strongest positive-momentum names, cutting a position the
moment its own short momentum turns down. Fully deterministic (no clock, no
random, no network): same bar stream -> same orders.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars  # noqa: E402

LOOKBACK = 6        # bars over which momentum is measured
HIST_MIN = 10       # bars of history required before a symbol is tradeable
POS_BUDGET = 5      # how many symbols to hold at once
SLICE = 20          # % of live equity per fresh buy (weight cap still applies)
SLIPPAGE_BPS = 150  # slippage + impact + fee bound
BUY_MIN = 100_050   # momentum ratio (x100000) that counts as an uptrend
SELL_BELOW = 99_900 # a fall below this exits the position (locks the gain)

_close = {}


def _append(state):
    """Record every new close from the latest bars; build history during warm-up too."""
    for bar in state.latest.values():
        sym = bar["symbol"]
        c = int(bar["c"])
        h = _close.setdefault(sym, [])
        if not h or h[-1] != c:
            h.append(c)


def _momentum(slist):
    """Latest close vs the close LOOKBACK bars ago, x100000, exact integer math."""
    if len(slist) <= LOOKBACK:
        return 0
    return 100000 * slist[-1] // slist[-1 - LOOKBACK]


def on_batch(state, batch):
    # Build history regardless of warm-up so trading can start as soon as the
    # scored window begins, but never place an order while warming up.
    _append(state)
    if state.warming_up:
        return []

    orders = []
    held = set(state.positions.keys())

    # 1) exit positions whose short momentum has faded
    for sym in sorted(held):
        slist = _close.get(sym, [])
        if len(slist) > LOOKBACK and _momentum(slist) < SELL_BELOW:
            pos = state.positions.get(sym)
            qty = pos.qty if pos is not None else 0
            if qty:
                orders.append({
                    "side": "sell",
                    "symbol": sym,
                    "qty": str(qty),  # asset units at qty_scale: the whole holding
                    "max_slippage_bps": SLIPPAGE_BPS,
                })

    # 2) rotate into the strongest positive-momentum names not yet held
    decided = set()
    candidates = []
    for sym in state.hello["symbols"]:
        s = sym["symbol"]
        if s in held:
            continue
        slist = _close.get(s, [])
        if len(slist) < HIST_MIN:
            continue
        r = _momentum(slist)
        if r >= BUY_MIN:
            candidates.append((r, s))
    candidates.sort(reverse=True)

    for _r, s in candidates:
        if len(held) + len(decided) >= POS_BUDGET:
            break
        if len(orders) >= state.hello["caps"]["max_orders_per_bar"]:
            break
        notional = int(state.equity * SLICE // 100)
        room = state.weight_room(s)
        if notional > room:
            notional = room
        if notional < int(state.hello["fees"]["min_notional_quote_units"]):
            continue
        orders.append({
            "side": "buy",
            "symbol": s,
            "notional_quote_units": str(notional),
            "max_slippage_bps": SLIPPAGE_BPS,
        })
        decided.add(s)

    return orders


makefun_bars.run(on_batch)
