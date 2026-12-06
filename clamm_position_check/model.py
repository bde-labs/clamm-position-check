from typing import Dict, List, NamedTuple, Optional, Tuple

MAX_FILE_BYTES = 200000
MIN_TICK = -887272
MAX_TICK = 887272
MIN_SQRT_RATIO = 4295128739
MAX_SQRT_RATIO = 1461446703485210103287273052203988822378723970342
Q96 = 1 << 96
Q128 = 1 << 128
MOD256 = 1 << 256
MAX128 = (1 << 128) - 1
KNOWN_PAIRS = ((100, 1), (500, 10), (3000, 60), (10000, 200), (200, 4), (300, 6), (400, 8))


class InputError(Exception):
    pass


class Amounts(NamedTuple):
    direction: str
    amount0: int
    amount1: int


class Side(NamedTuple):
    outside0: int
    outside1: int


class Fees(NamedTuple):
    global0: int
    global1: int
    lower: Side
    upper: Side
    last0: int
    last1: int
    owed0: int
    owed1: int
    declared0: Tuple[bool, Optional[int]]
    declared1: Tuple[bool, Optional[int]]


class Snapshot(NamedTuple):
    snap_id: str
    fee: int
    spacing: int
    price: int
    tick: int
    lower: int
    upper: int
    liquidity: int
    amounts: Optional[Amounts]
    fees: Optional[Fees]


class Finding(NamedTuple):
    file: str
    snap_id: str
    check: str
    severity: str
    message: str


Row = Tuple[str, str, str]
Rows = List[Row]
Raw = Dict[str, object]
