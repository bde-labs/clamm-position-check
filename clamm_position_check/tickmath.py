"""Integer tick math. The ratio function follows the MIT-licensed TickMath in the Uniswap SDK (see NOTICES.md)."""
from typing import Tuple

from .model import MAX_TICK, MIN_SQRT_RATIO, MAX_SQRT_RATIO, MIN_TICK

MAX_UINT256 = (1 << 256) - 1
FACTORS: Tuple[int, ...] = (
    0xfff97272373d413259a46990580e213a, 0xfff2e50f5f656932ef12357cf3c7fdcc, 0xffe5caca7e10e4e61c3624eaa0941cd0,
    0xffcb9843d60f6159c9db58835c926644, 0xff973b41fa98c081472e6896dfb254c0, 0xff2ea16466c96a3843ec78b326b52861,
    0xfe5dee046a99a2a811c461f1969c3053, 0xfcbe86c7900a88aedcffc83b479aa3a4, 0xf987a7253ac413176f2b074cf7815e54,
    0xf3392b0822b70005940c7a398e4b70f3, 0xe7159475a2c29b7443b29c7fa6e889d9, 0xd097f3bdfd2022b8845ad8f792aa5825,
    0xa9f746462d870fdf8a65dc1f90e061e5, 0x70d869a156d2a1b890bb3df62baf32f7, 0x31be135f97d08fd981231505542fcfa6,
    0x9aa508b5b7a84e1c677de54f3e99bc9, 0x5d6af8dedb81196699c329225ee604, 0x2216e584f5fa1ea926041bedfe98,
    0x48a170391f7dc42444e8fa2,
)


def ratio_at_tick(tick: int) -> int:
    if tick < MIN_TICK or tick > MAX_TICK:
        raise ValueError("tick out of range")
    absolute = -tick if tick < 0 else tick
    ratio = 0xfffcb933bd6fad37aa2d162d1a594001 if absolute & 1 else 0x100000000000000000000000000000000
    for position, factor in enumerate(FACTORS):
        if absolute & (2 << position):
            ratio = (ratio * factor) >> 128
    if tick > 0:
        ratio = MAX_UINT256 // ratio
    low = ratio & 0xffffffff
    return (ratio >> 32) + (1 if low else 0)


def tick_at_ratio(price: int) -> int:
    if price < MIN_SQRT_RATIO or price >= MAX_SQRT_RATIO:
        raise ValueError("price out of range")
    low, high = MIN_TICK, MAX_TICK - 1
    while low < high:
        middle = (low + high + 1) // 2
        if ratio_at_tick(middle) <= price:
            low = middle
        else:
            high = middle - 1
    return low


def max_liquidity_per_tick(spacing: int) -> int:
    top = (MAX_TICK // spacing) * spacing
    bottom = -((-MIN_TICK // spacing) * spacing)
    return ((1 << 128) - 1) // ((top - bottom) // spacing + 1)
