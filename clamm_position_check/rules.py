from typing import Tuple

from .model import (KNOWN_PAIRS, MAX128, MAX_SQRT_RATIO, MAX_TICK, MIN_SQRT_RATIO, MIN_TICK, MOD256, Q96, Q128,
                    Amounts, Fees, Rows, Snapshot)
from .tickmath import max_liquidity_per_tick, ratio_at_tick, tick_at_ratio


def tick_range_rows(s: Snapshot) -> Rows:
    rows: Rows = []
    if not MIN_TICK <= s.lower < s.upper <= MAX_TICK:
        rows.append(("tick-range", "error", "need %d <= tick_lower < tick_upper <= %d, got %d and %d" % (MIN_TICK, MAX_TICK, s.lower, s.upper)))
    for name, value in (("tick_lower", s.lower), ("tick_upper", s.upper)):
        if value % s.spacing != 0:
            rows.append(("tick-range", "error", "%s %d is not a multiple of tick_spacing %d" % (name, value, s.spacing)))
    if (s.fee, s.spacing) not in KNOWN_PAIRS:
        rows.append(("tick-range", "warning", "fee %d with tick_spacing %d is not a known pair" % (s.fee, s.spacing)))
    limit = max_liquidity_per_tick(s.spacing)
    if s.liquidity > limit:
        rows.append(("tick-range", "error", "liquidity %d is above the per-tick maximum %d" % (s.liquidity, limit)))
    return rows


def price_tick_rows(s: Snapshot) -> Rows:
    if not MIN_SQRT_RATIO <= s.price < MAX_SQRT_RATIO:
        return [("price-tick", "error", "sqrt_price_x96 %d is outside %d to below %d" % (s.price, MIN_SQRT_RATIO, MAX_SQRT_RATIO))]
    expected = tick_at_ratio(s.price)
    if s.tick == expected:
        return []
    if s.tick == expected - 1 and expected > MIN_TICK and s.price == ratio_at_tick(expected):
        return []
    return [("price-tick", "error", "expected tick %d, stated %d" % (expected, s.tick))]


def ceil_div(left: int, right: int) -> int:
    return (left + right - 1) // right


def amount0(low: int, high: int, liquidity: int, up: bool) -> int:
    top = liquidity << 96
    if up:
        return ceil_div(ceil_div(top * (high - low), high), low)
    return (top * (high - low) // high) // low


def amount1(low: int, high: int, liquidity: int, up: bool) -> int:
    return ceil_div(liquidity * (high - low), Q96) if up else liquidity * (high - low) // Q96


def pair(s: Snapshot, up: bool) -> Tuple[int, int]:
    a, b, c = ratio_at_tick(s.lower), ratio_at_tick(s.upper), s.price
    if s.tick < s.lower:
        return amount0(a, b, s.liquidity, up), 0
    if s.tick < s.upper:
        return amount0(c, b, s.liquidity, up), amount1(a, c, s.liquidity, up)
    return 0, amount1(a, b, s.liquidity, up)


def amounts_rows(s: Snapshot, stated: Amounts) -> Rows:
    up = stated.direction == "add"
    expected = pair(s, up)
    other = pair(s, not up)
    rows: Rows = []
    for index, value in enumerate((stated.amount0, stated.amount1)):
        if value != expected[index]:
            note = " (rounded the wrong way)" if value == other[index] else ""
            rows.append(("amounts", "error", "%s amount%d: expected %d, stated %d%s" % (stated.direction, index, expected[index], value, note)))
    return rows


def inside_growth(s: Snapshot, glob: int, lower: int, upper: int) -> int:
    below = lower if s.tick >= s.lower else (glob - lower) % MOD256
    above = upper if s.tick < s.upper else (glob - upper) % MOD256
    return (glob - below - above) % MOD256


def fees_rows(s: Snapshot, f: Fees) -> Rows:
    rows: Rows = []
    for index in (0, 1):
        glob = (f.global0, f.global1)[index]
        side = (f.lower.outside0, f.lower.outside1)[index], (f.upper.outside0, f.upper.outside1)[index]
        last, owed = (f.last0, f.last1)[index], (f.owed0, f.owed1)[index]
        flag, said = (f.declared0, f.declared1)[index]
        inside = inside_growth(s, glob, side[0], side[1])
        expected = (((inside - last) % MOD256) * s.liquidity // Q128) % (MAX128 + 1)
        if flag and said is None:
            rows.append(("fee-growth", "error", "inside%d is null but the wrap-around value %d is valid" % (index, inside)))
        elif flag and said != inside:
            rows.append(("fee-growth", "error", "inside%d: expected %d, stated %d" % (index, inside, said)))
        if owed != expected:
            note = " (clamped to zero)" if owed == 0 else ""
            rows.append(("fee-growth", "error", "tokens_owed%d: expected %d, stated %d%s" % (index, expected, owed, note)))
    return rows


def check_snapshot(s: Snapshot) -> Rows:
    rows = tick_range_rows(s)
    price_rows = price_tick_rows(s)
    rows.extend(price_rows)
    if s.amounts is not None and not price_rows and MIN_TICK <= s.lower < s.upper <= MAX_TICK:
        rows.extend(amounts_rows(s, s.amounts))
    if s.fees is not None:
        rows.extend(fees_rows(s, s.fees))
    return rows
