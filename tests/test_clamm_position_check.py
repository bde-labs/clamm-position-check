import io
import json
import math
import os
import unittest
from typing import Any, Dict, List, Optional, Tuple, Union

from clamm_position_check.cli import main
from clamm_position_check.model import MAX_SQRT_RATIO, MAX_TICK, MIN_SQRT_RATIO, MIN_TICK, Q128
from clamm_position_check.tickmath import max_liquidity_per_tick, ratio_at_tick, tick_at_ratio

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")
NL = chr(10)
Doc = Dict[str, Any]
M = 2 ** 256
Q96 = 2 ** 96


def sample(name: str) -> Doc:
    with open(os.path.join(SAMPLES, name), "r", encoding="utf-8") as handle:
        found: Doc = json.load(handle)
    return found


def pool(sid: str = "p", **changes: Any) -> Doc:
    base: Doc = {"id": sid, "fee": 3000, "tick_spacing": 60, "sqrt_price_x96": str(Q96), "tick": 0, "tick_lower": -600, "tick_upper": 600, "liquidity": "1000000000000000000"}
    base.update(changes)
    return base


def run(source: Union[Doc, str, bytes], *flags: str) -> Tuple[int, str, str]:
    if isinstance(source, dict):
        source = json.dumps(source if "snapshots" in source else {"snapshots": [source]})
    data = source if isinstance(source, bytes) else source.encode("utf-8")
    out, err = io.StringIO(), io.StringIO()
    code = main(list(flags) + ["t.json"], out, err, lambda path: data)
    return code, out.getvalue(), err.getvalue()


def rows(out: str, sid: str, check: str, severity: Optional[str] = None) -> List[str]:
    return [r for r in out.split(NL) if r.startswith("t.json:%s %s " % (sid, check)) and (severity is None or (" %s: " % severity) in r)]


def fee_block(glob: int, lower: int, upper: int, last: int, inside: Optional[int], owed: int) -> Doc:
    both = {"outside0": str(lower), "outside1": str(lower)}
    top = {"outside0": str(upper), "outside1": str(upper)}
    shown = None if inside is None else str(inside)
    return {"fee_growth_global0_x128": str(glob), "fee_growth_global1_x128": str(glob), "lower": both, "upper": top,
            "inside_last0": str(last), "inside_last1": str(last), "tokens_owed0": str(owed), "tokens_owed1": str(owed), "inside0": shown, "inside1": shown}


class ClammTests(unittest.TestCase):
    def test_ratio_constants_and_zero(self) -> None:
        self.assertEqual(ratio_at_tick(MIN_TICK), 4295128739)
        self.assertEqual(ratio_at_tick(MAX_TICK), MAX_SQRT_RATIO)
        self.assertEqual(ratio_at_tick(MIN_TICK), MIN_SQRT_RATIO)
        self.assertEqual(ratio_at_tick(0), Q96)

    def test_known_ratios(self) -> None:
        self.assertEqual(ratio_at_tick(-600), 76886731765546235930195592750)
        self.assertEqual(ratio_at_tick(600), 81640896826356156310682304526)
        self.assertEqual(ratio_at_tick(100), 79625275426524748796330556128)

    def test_inverse_results(self) -> None:
        self.assertEqual(tick_at_ratio(Q96), 0)
        self.assertEqual(tick_at_ratio(Q96 - 1), -1)
        self.assertEqual(tick_at_ratio(ratio_at_tick(100)), 100)
        self.assertEqual(tick_at_ratio(ratio_at_tick(100) - 1), 99)
        self.assertEqual(tick_at_ratio(ratio_at_tick(-1) - 1), -2)

    def test_float_trap_shows_why_integers_are_required(self) -> None:
        wrong = 0
        for tick in range(-2000, 0):
            guess = math.floor(math.log((ratio_at_tick(tick) / 2 ** 96) ** 2, 1.0001))
            if guess != tick:
                wrong += 1
            self.assertEqual(tick_at_ratio(ratio_at_tick(tick)), tick)
        self.assertGreaterEqual(wrong, 1900)

    def test_full_tick_range_is_valid_at_spacing_one(self) -> None:
        code, out, _ = run(pool(tick_lower=-887272, tick_upper=887272, fee=100, tick_spacing=1, liquidity="1"))
        self.assertEqual(rows(out, "p", "tick-range"), [])
        self.assertEqual(code, 0)

    def test_full_range_at_spacing_sixty_gives_two_errors(self) -> None:
        _, out, _ = run(pool(tick_lower=-887272, tick_upper=887272, liquidity="1"))
        self.assertEqual(len(rows(out, "p", "tick-range", "error")), 2)
        self.assertIn("tick_lower -887272 is not a multiple of tick_spacing 60", out)

    def test_aligned_full_range_at_spacing_sixty_is_valid(self) -> None:
        _, out, _ = run(pool(tick_lower=-887220, tick_upper=887220, liquidity="1"))
        self.assertEqual(rows(out, "p", "tick-range"), [])

    def test_equal_and_out_of_bound_ticks_are_errors(self) -> None:
        _, out, _ = run(pool(tick_lower=60, tick_upper=60))
        self.assertEqual(len(rows(out, "p", "tick-range", "error")), 1)
        _, out, _ = run(pool(tick_lower=0, tick_upper=887273, fee=100, tick_spacing=1))
        self.assertIn("need -887272 <= tick_lower < tick_upper <= 887272, got 0 and 887273", out)

    def test_unknown_fee_and_spacing_pair_is_a_warning(self) -> None:
        code, out, _ = run(pool(fee=500))
        self.assertEqual(len(rows(out, "p", "tick-range", "warning")), 1)
        self.assertEqual(code, 0)

    def test_max_liquidity_per_tick_values(self) -> None:
        self.assertEqual(max_liquidity_per_tick(1), 191757530477355301479181766273477)
        self.assertEqual(max_liquidity_per_tick(10), 1917569901783203986719870431555990)
        self.assertEqual(max_liquidity_per_tick(60), 11505743598341114571880798222544994)
        self.assertEqual(max_liquidity_per_tick(200), 38350317471085141830651933667504588)

    def test_liquidity_above_the_per_tick_maximum_is_an_error(self) -> None:
        _, out, _ = run(pool(liquidity=str(max_liquidity_per_tick(60) + 1)))
        self.assertEqual(len(rows(out, "p", "tick-range", "error")), 1)
        _, out, _ = run(pool(liquidity=str(max_liquidity_per_tick(60))))
        self.assertEqual(rows(out, "p", "tick-range", "error"), [])

    def test_price_outside_the_ratio_bounds_is_an_error(self) -> None:
        self.assertEqual(len(rows(run(pool(sqrt_price_x96=str(MAX_SQRT_RATIO)))[1], "p", "price-tick", "error")), 1)
        self.assertEqual(len(rows(run(pool(sqrt_price_x96="4295128738"))[1], "p", "price-tick", "error")), 1)

    def test_price_just_below_a_tick_with_that_tick_is_an_error(self) -> None:
        _, out, _ = run(pool(sqrt_price_x96=str(ratio_at_tick(100) - 1), tick=100))
        self.assertTrue(any("expected tick 99, stated 100" in r for r in rows(out, "p", "price-tick", "error")))

    def test_price_on_a_boundary_passes_with_tick_or_tick_minus_one(self) -> None:
        for tick in (100, 99):
            _, out, _ = run(pool(sqrt_price_x96=str(ratio_at_tick(100)), tick=tick))
            self.assertEqual(rows(out, "p", "price-tick"), [])

    def test_one_below_is_an_error_off_the_boundary(self) -> None:
        for price, tick in ((ratio_at_tick(100) + 1, 99), (ratio_at_tick(100), 98), (ratio_at_tick(100), 101)):
            _, out, _ = run(pool(sqrt_price_x96=str(price), tick=tick))
            self.assertTrue(any("expected tick 100, stated %d" % tick in r for r in rows(out, "p", "price-tick", "error")))

    def test_minimum_tick_has_no_one_below_state(self) -> None:
        _, out, _ = run(pool(sqrt_price_x96=str(MIN_SQRT_RATIO), tick=MIN_TICK - 1, tick_lower=-887220, tick_upper=0))
        self.assertTrue(any("expected tick -887272, stated -887273" in r for r in rows(out, "p", "price-tick", "error")))

    def test_amounts_at_tick_zero_round_by_direction(self) -> None:
        add = {"direction": "add", "amount0": "29553010879137170", "amount1": "29553010879137170"}
        remove = {"direction": "remove", "amount0": "29553010879137169", "amount1": "29553010879137169"}
        self.assertEqual(run(pool(amounts=add))[0], 0)
        self.assertEqual(run(pool(amounts=remove))[0], 0)

    def test_amounts_rounded_the_wrong_way_are_named(self) -> None:
        wrong = {"direction": "remove", "amount0": "29553010879137170", "amount1": "29553010879137170"}
        code, out, _ = run(pool(amounts=wrong))
        self.assertEqual(code, 1)
        self.assertTrue(any("(rounded the wrong way)" in r for r in rows(out, "p", "amounts", "error")))
        other = {"direction": "add", "amount0": "29553010879137169", "amount1": "29553010879137169"}
        self.assertEqual(len(rows(run(pool(amounts=other))[1], "p", "amounts", "error")), 2)

    def test_amounts_below_the_range_are_all_token0(self) -> None:
        shown = {"direction": "add", "amount0": "60005999255049927", "amount1": "0"}
        self.assertEqual(run(pool(sqrt_price_x96=str(ratio_at_tick(-700)), tick=-700, amounts=shown))[0], 0)
        off = {"direction": "add", "amount0": "60005999255049926", "amount1": "0"}
        self.assertEqual(len(rows(run(pool(sqrt_price_x96=str(ratio_at_tick(-700)), tick=-700, amounts=off))[1], "p", "amounts", "error")), 1)

    def test_amounts_above_the_range_are_all_token1(self) -> None:
        shown = {"direction": "remove", "amount0": "0", "amount1": "60005999255049926"}
        self.assertEqual(run(pool(sqrt_price_x96=str(ratio_at_tick(700)), tick=700, amounts=shown))[0], 0)

    def test_amounts_are_skipped_when_the_price_check_fails(self) -> None:
        wrong = {"direction": "add", "amount0": "1", "amount1": "1"}
        _, out, _ = run(pool(tick=5, amounts=wrong))
        self.assertEqual(rows(out, "p", "amounts"), [])
        self.assertEqual(len(rows(out, "p", "price-tick", "error")), 1)

    def test_fee_growth_with_wrap_around_inside_passes(self) -> None:
        q = Q128
        owed = ((M - 100 * q) * 10 ** 6 // q) % 2 ** 128
        doc = pool(liquidity="1000000", fees=fee_block(1000 * q, 600 * q, 500 * q, 0, M - 100 * q, owed))
        self.assertEqual(run(doc)[0], 0)

    def test_fee_growth_later_snapshot_owes_300_million(self) -> None:
        q = Q128
        doc = pool(liquidity="1000000", fees=fee_block(1300 * q, 600 * q, 500 * q, M - 100 * q, 200 * q, 300000000))
        self.assertEqual(run(doc)[0], 0)

    def test_null_inside_is_an_error(self) -> None:
        q = Q128
        doc = pool(liquidity="1000000", fees=fee_block(1300 * q, 600 * q, 500 * q, M - 100 * q, None, 300000000))
        code, out, _ = run(doc)
        self.assertEqual(code, 1)
        self.assertTrue(any("inside0 is null but the wrap-around value" in r for r in rows(out, "p", "fee-growth", "error")))

    def test_tokens_owed_clamped_to_zero_is_named(self) -> None:
        q = Q128
        doc = pool(liquidity="1000000", fees=fee_block(1300 * q, 600 * q, 500 * q, M - 100 * q, 200 * q, 0))
        _, out, _ = run(doc)
        self.assertTrue(any("tokens_owed0: expected 300000000, stated 0 (clamped to zero)" in r for r in rows(out, "p", "fee-growth", "error")))

    def test_declared_inside_that_differs_is_an_error(self) -> None:
        q = Q128
        doc = pool(liquidity="1000000", fees=fee_block(1300 * q, 600 * q, 500 * q, M - 100 * q, 100 * q, 300000000))
        _, out, _ = run(doc)
        self.assertTrue(any("inside0: expected %d, stated %d" % (200 * q, 100 * q) in r for r in rows(out, "p", "fee-growth", "error")))

    def test_tick_above_the_range_uses_global_minus_outside_upper(self) -> None:
        q = Q128
        glob, lower, upper, last, liquidity = 50 * q, 7 * q, 11 * q, 3 * q, 10 ** 6
        inside = (glob - lower - (glob - upper)) % M
        owed = (((inside - last) % M) * liquidity // q) % 2 ** 128
        self.assertEqual(inside, 4 * q)
        self.assertEqual(owed, 1000000)
        doc = pool(sqrt_price_x96=str(ratio_at_tick(700)), tick=700, liquidity=str(liquidity), fees=fee_block(glob, lower, upper, last, inside, owed))
        self.assertEqual(run(doc)[0], 0)
        wrong = pool(sqrt_price_x96=str(ratio_at_tick(700)), tick=700, liquidity=str(liquidity), fees=fee_block(glob, lower, upper, last, inside, owed + 1))
        self.assertEqual(run(wrong)[0], 1)

    def test_valid_sample_exits_zero(self) -> None:
        code, out, _ = run(sample("valid.json"))
        self.assertEqual(code, 0)
        self.assertEqual(out, "files: 1, snapshots: 3, errors: 0" + NL)

    def test_amounts_sample_flags_only_the_wrong_way_snapshot(self) -> None:
        code, out, _ = run(sample("amounts.json"))
        self.assertEqual(code, 1)
        self.assertEqual(len(rows(out, "tick0-wrong", "amounts", "error")), 2)
        self.assertTrue(out.endswith("files: 1, snapshots: 5, errors: 2" + NL))

    def test_fees_sample_flags_the_null_and_clamped_snapshots(self) -> None:
        code, out, _ = run(sample("fees.json"))
        self.assertEqual(code, 1)
        self.assertEqual(len(rows(out, "fees-null", "fee-growth", "error")), 2)
        self.assertEqual(len(rows(out, "fees-clamped", "fee-growth", "error")), 2)
        self.assertEqual(rows(out, "fees-first", "fee-growth"), [])
        self.assertEqual(rows(out, "fees-later", "fee-growth"), [])

    def test_json_output_has_summary_and_findings(self) -> None:
        code, out, _ = run(sample("amounts.json"), "--json")
        found = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(found["summary"], "files: 1, snapshots: 5, errors: 2")
        self.assertEqual(found["findings"][0]["id"], "tick0-wrong")

    def test_invalid_inputs_exit_two(self) -> None:
        missing = pool()
        del missing["tick_spacing"]
        cases = [("{bad", "invalid JSON"), (missing, "snapshot p is missing tick_spacing"),
                 (pool(liquidity="-1"), "snapshot p liquidity must be a decimal string of digits"),
                 (pool(sqrt_price_x96="1.5"), "snapshot p sqrt_price_x96 must be a decimal string of digits"),
                 (pool(sqrt_price_x96=str(2 ** 160)), "snapshot p sqrt_price_x96 is out of range"),
                 (pool(liquidity=str(2 ** 128)), "snapshot p liquidity is out of range"),
                 (pool(tick_spacing=0), "tick_spacing must be a whole number from 1 to 32767")]
        for source, message in cases:
            code, out, err = run(source)
            self.assertEqual((code, out), (2, ""))
            self.assertEqual(err, "error: t.json: %s" % message + NL)

    def test_float_nan_nesting_and_duplicate_ids_exit_two(self) -> None:
        self.assertEqual(run(json.dumps({"snapshots": [pool()]}).replace('"tick": 0', '"tick": 0.5'))[0], 2)
        self.assertEqual(run('{"snapshots": NaN}')[0], 2)
        self.assertEqual(run("[" * 5000 + "]" * 5000)[0], 2)
        self.assertEqual(run({"snapshots": [pool(), pool()]})[2], "error: t.json: snapshot ids must be unique" + NL)

    def test_empty_bad_utf8_and_oversized_files_exit_two(self) -> None:
        self.assertEqual(run("   ")[2], "error: t.json: the file is empty" + NL)
        self.assertEqual(run(b"@" + bytes([255]))[2], "error: t.json: the file is not valid UTF-8" + NL)
        self.assertEqual(run(b" " * 200001)[2], "error: t.json: the file is over 200000 bytes" + NL)

    def test_usage_errors_exit_two(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(main(["--nope", "x.json"], out, err), 2)
        self.assertEqual(err.getvalue(), "error: expected [--json] FILE..." + NL)
        self.assertEqual(main([], io.StringIO(), io.StringIO()), 2)
        self.assertEqual(main(["--json", "--json", "x.json"], io.StringIO(), io.StringIO()), 2)

    def test_two_files_report_in_order(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        files = {"a.json": json.dumps(sample("amounts.json")).encode(), "b.json": json.dumps(sample("fees.json")).encode()}
        code = main(["a.json", "b.json"], out, err, lambda path: files[path])
        text = out.getvalue()
        self.assertEqual(code, 1)
        self.assertLess(text.index("a.json:tick0-wrong"), text.index("b.json:fees-null"))
        self.assertTrue(text.endswith("files: 2, snapshots: 9, errors: 6" + NL))


if __name__ == "__main__":
    unittest.main()
