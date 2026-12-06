# clamm-position-check

Offline integer-math checker for synthetic Uniswap-v3-style concentrated-liquidity position snapshots verifying tick ranges, price-tick alignment, token amounts, and modulo-2^256 fee growth.

[![Checks](https://github.com/bde-labs/clamm-position-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/clamm-position-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx`, install with `pipx`, or run the module from a clone (Python 3.9+, standard library only, integers only, no network, no chain connection; only reads files):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/clamm-position-check clamm-position-check path/to/snapshots.json

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/clamm-position-check
clamm-position-check [--json] FILE...

# Or clone and run on bundled synthetic samples
git clone https://github.com/bde-labs/clamm-position-check.git && cd clamm-position-check
python3 -B -m clamm_position_check samples/amounts.json
bash check
```

Example output on `samples/valid.json` and `samples/amounts.json`:

```text
files: 1, snapshots: 3, errors: 0
```

```text
samples/amounts.json:tick0-wrong amounts error: remove amount0: expected 29553010879137169, stated 29553010879137170 (rounded the wrong way)
samples/amounts.json:tick0-wrong amounts error: remove amount1: expected 29553010879137169, stated 29553010879137170 (rounded the wrong way)
files: 1, snapshots: 5, errors: 2
```

## Disclaimer

**This is an engineering demo on made-up data. It gives no financial, trading or liquidity-provision advice, recommends no token or pool, and is not an audit.** A clean run does not mean a pool or an indexer is correct.

## Input

Each file is JSON `{"snapshots": [...]}`. A snapshot has `id`, `fee`, `tick_spacing`, `sqrt_price_x96` (a decimal string), `tick`, `tick_lower`, `tick_upper` and `liquidity` (a decimal string), and optionally `amounts` (`direction` add or remove, `amount0`, `amount1`) and `fees` (the fee-growth values; `inside0` and `inside1` are optional declared intermediates, and `null` means the producer reported a revert or underflow). All large numbers are decimal strings.

## What it checks

1. **tick-range**: ticks within the hard limits, lower below upper, both on the tick grid, a warning for an unknown `(fee, spacing)` pair, and liquidity within the per-tick maximum.
2. **price-tick**: the price is in range and the stated tick is the greatest tick whose ratio is at or below the price. The tick one below is accepted only when the price equals that tick's ratio exactly: the state a pool leaves after a swap that ends on a tick boundary.
3. **amounts**: token amounts for the position from the whitepaper formulas, with deposits rounded up and withdrawals rounded down. A wrong amount that equals the other direction's result is reported as rounded the wrong way.
4. **fee-growth**: fees inside the range and the tokens owed, all with wrap-around arithmetic modulo 2^256. An intermediate that looks huge can be right; a producer that reports `null` or clamps to zero is reported.

Output is one line per finding, `<file>:<id> <check> <severity>: <message>`, then a summary (or structured JSON with `--json`). Exit `1` if any finding is an error, `0` otherwise, `2` for unreadable or invalid input.

## Why integers

Floating-point logarithms give the wrong tick on exact boundaries. One test counts how many of the 2,000 ticks from -2000 to -1 a float formula gets wrong, to document why this tool never uses floats for prices. That test is the only place a float appears.

## Third-party notice

The tick-to-price function follows the MIT-licensed TickMath of the Uniswap SDK. The notice is in `NOTICES.md`. No code from the Uniswap v3-core or v4-core pool contracts is used; the amount and fee formulas are written from the published whitepaper equations.

## Limits

Swaps, oracle observations, protocol fees, tick bitmap traversal, liquidity bookkeeping across many positions, v4 hooks and reading chain data are out of scope. Which chains enable the 200, 300 and 400 fee tiers is not checked, so those pairs are known and others only warn. Other CLAMM forks may use different constants.

## Contributing

Bug reports and feature requests are welcome in [Issues](https://github.com/bde-labs/clamm-position-check/issues). Questions and usage ideas belong in [Discussions](https://github.com/bde-labs/clamm-position-check/discussions).
