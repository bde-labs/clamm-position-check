import json
from typing import Any, Dict, List, NoReturn, Optional, Tuple

from .model import MAX128, MOD256, Amounts, Fees, InputError, Side, Snapshot

Obj = Dict[str, Any]
INT24_LOW = -8388608
INT24_HIGH = 8388607


def refuse_constant(name: str) -> NoReturn:
    raise InputError("invalid JSON constant")


def refuse_float(text: str) -> NoReturn:
    raise InputError("a number with a fraction or exponent is not allowed")


def parse_json(text: str) -> Any:
    try:
        return json.loads(text, parse_constant=refuse_constant, parse_float=refuse_float)
    except (ValueError, RecursionError):
        raise InputError("invalid JSON")


def need(node: Any, key: str, where: str) -> Any:
    if not isinstance(node, dict):
        raise InputError("%s must be an object" % where)
    if key not in node:
        raise InputError("%s is missing %s" % (where, key))
    return node[key]


def whole(value: Any, name: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < low or value > high:
        raise InputError("%s must be a whole number from %d to %d" % (name, low, high))
    return value


def uint(value: Any, name: str, limit: int) -> int:
    if not isinstance(value, str) or value == "" or len(value) > 80 or not value.isascii() or not value.isdigit():
        raise InputError("%s must be a decimal string of digits" % name)
    if len(value) > 1 and value[0] == "0":
        raise InputError("%s must not have leading zeros" % name)
    found = int(value)
    if found >= limit:
        raise InputError("%s is out of range" % name)
    return found


def word(value: Any, name: str) -> str:
    if not isinstance(value, str) or value == "" or len(value) > 40 or not value.isprintable() or " " in value:
        raise InputError("%s must be a short word without spaces" % name)
    return value


def declared(node: Obj, key: str, where: str) -> Tuple[bool, Optional[int]]:
    if key not in node:
        return (False, None)
    if node[key] is None:
        return (True, None)
    return (True, uint(node[key], where + " " + key, MOD256))


def load_fees(node: Any, where: str) -> Fees:
    sides: List[Side] = []
    for name in ("lower", "upper"):
        part = need(node, name, where)
        sides.append(Side(uint(need(part, "outside0", where + " " + name), where + " outside0", MOD256),
                          uint(need(part, "outside1", where + " " + name), where + " outside1", MOD256)))
    return Fees(uint(need(node, "fee_growth_global0_x128", where), where + " fee_growth_global0_x128", MOD256),
                uint(need(node, "fee_growth_global1_x128", where), where + " fee_growth_global1_x128", MOD256),
                sides[0], sides[1],
                uint(need(node, "inside_last0", where), where + " inside_last0", MOD256),
                uint(need(node, "inside_last1", where), where + " inside_last1", MOD256),
                uint(need(node, "tokens_owed0", where), where + " tokens_owed0", MAX128 + 1),
                uint(need(node, "tokens_owed1", where), where + " tokens_owed1", MAX128 + 1),
                declared(node, "inside0", where), declared(node, "inside1", where))


def load_snapshot(node: Any, index: int) -> Snapshot:
    where = "snapshot %d" % (index + 1)
    snap_id = word(need(node, "id", where), where + " id")
    where = "snapshot " + snap_id
    amounts: Optional[Amounts] = None
    fees: Optional[Fees] = None
    if node.get("amounts") is not None:
        part = node["amounts"]
        direction = need(part, "direction", where + " amounts")
        if direction not in ("add", "remove"):
            raise InputError("%s amounts direction must be add or remove" % where)
        amounts = Amounts(direction, uint(need(part, "amount0", where + " amounts"), where + " amount0", MOD256),
                          uint(need(part, "amount1", where + " amounts"), where + " amount1", MOD256))
    if node.get("fees") is not None:
        fees = load_fees(node["fees"], where + " fees")
    return Snapshot(snap_id, whole(need(node, "fee", where), "fee", 0, 16777215),
                    whole(need(node, "tick_spacing", where), "tick_spacing", 1, 32767),
                    uint(need(node, "sqrt_price_x96", where), where + " sqrt_price_x96", 1 << 160),
                    whole(need(node, "tick", where), "tick", INT24_LOW, INT24_HIGH),
                    whole(need(node, "tick_lower", where), "tick_lower", INT24_LOW, INT24_HIGH),
                    whole(need(node, "tick_upper", where), "tick_upper", INT24_LOW, INT24_HIGH),
                    uint(need(node, "liquidity", where), where + " liquidity", MAX128 + 1), amounts, fees)


def load_snapshots(text: str) -> List[Snapshot]:
    items = need(parse_json(text), "snapshots", "the file")
    if not isinstance(items, list) or not 1 <= len(items) <= 200:
        raise InputError("snapshots must be a list of 1 to 200 entries")
    found = [load_snapshot(item, i) for i, item in enumerate(items)]
    if len(set(s.snap_id for s in found)) != len(found):
        raise InputError("snapshot ids must be unique")
    return found
