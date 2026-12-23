# revbell

Write your own pricing rules for Revbell, in Python.

```sh
pip install revbell
```

A rule is a Python file. Its **handler** reads your data, decides, and proposes changes. Revbell runs it, checks the changes, and shows them as recommendations, or sends them to your PMS if an autopilot watches them.

```python
"""Raise every uh_cat of a property on the dates that sold well yesterday."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta

from revbell import Context, on


@dataclass(frozen=True)
class Params:
    units: float = 10
    """Prices rise on the dates that sold more units than this yesterday."""

    step: float = 10
    """The rise in price."""


@on.night
def handler(context: Context[Params]) -> None:
    yesterday = context.today - timedelta(days=1)
    pickup = defaultdict[tuple, float](float)
    for booking in context.bookings(booked_from=yesterday, booked_to=yesterday):
        pickup[booking.property, booking.occupation_date] += booking.units

    # The other grid types follow the main one through the buy-ups.
    main = [g.grid_type for g in context.grid_types() if g.is_main]
    units, step = context.params.units, context.params.step
    for price in context.prices(grid_type=main):
        if pickup[price.property, price.occupation_date] > units:
            reason = f"More than {units} units sold yesterday"
            context.set_price(price, price.amount + step, reason=reason)
```

## A rule says what it does

- **The text at the top of the file** says what the rule does. It is required.
- **`Params`** is what the rule asks for: thresholds, codes, choices. Each field has a type and a text under it, both required. Revbell reads them to build the form where the values are set, for each use of the rule, and checks the values before the rule runs: a code that does not exist is refused. The same file then works for every customer and every property.
- **The decorator** says when the rule runs: `@on.night`, `@on.bookings_updated`, `@on.schedule("07:00")`.

## A rule is a step of a chain

Each night, Revbell runs chains of steps on your uh_cats: its alerts, then your rules, in the order you choose. A rule reads what the steps before it recommended with `context.chain_recommendation_uh_cat_dates()`, and keeps, changes or withdraws it; on a cell, the last step to set it wins. A rule can also be the first step, or replace Revbell's alerts: [`occupancy_price.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/examples/occupancy_price.py) works alone, [`cents.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/examples/cents.py) and [`block_raise.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/examples/block_raise.py) correct the alerts. Which chain a rule is in, and on which uh_cats, is set in the app, never in the code.

## What a rule can do

- **What it reads and does:** [`context.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/context.py)
- **The fields of what it reads:** [`tables.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/tables.py)
- **What it raises on a change it cannot make:** [`errors.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/errors.py)
- **When it runs:** [`on.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/on.py)
- **What it asks for:** [`params.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/params.py)
- **More rules:** [`examples`](https://github.com/revbell-org/revbell-python/tree/main/src/revbell/examples), installed with the package in `revbell/examples`

Between reading and acting, everything is plain Python: numpy, pandas and scikit-learn are installed where the rule runs, and `pd.DataFrame(context.bookings())` makes a table of any list. Your buy-ups still apply: pricing a reference uh_cat also moves those that follow it.

A rule has 5 minutes. It reads its data through `context` only, cannot send anything to your PMS by itself, and cannot go past your minimum and maximum prices.

## License

[Apache 2.0](https://github.com/revbell-org/revbell-python/blob/main/LICENSE).
