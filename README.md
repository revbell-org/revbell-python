# revbell

Write scripts for your Revbell automations, in Python.

```sh
pip install revbell
```

A script is a Python file. Its **handler** reads your data, decides, and proposes changes. Revbell runs it as a step of an automation, checks the changes, and shows them as recommendations, or sends them to your PMS if an autopilot watches them.

```python
"""Raise every uh_cat of a property on the dates that sold well yesterday."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta

from revbell import Context


@dataclass(frozen=True)
class Params:
    units: float = 10
    """Prices rise on the dates that sold more units than this yesterday."""

    step: float = 10
    """The rise in price."""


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

## A script says what it does

- **The text at the top of the file** says what the script does. It is required.
- **`handler`** is the function Revbell calls, with the context.
- **`Params`** is what the script asks for: thresholds, codes, choices. Each field has a type and a text under it, both required. Revbell reads them to build the form where the values are set, for each use of the script, and checks the values before the script runs: a code that does not exist is refused. The same file then works for every customer and every property.

## A script is a step of an automation

An automation is a sequence of steps, set in the app: a trigger that says when it runs (each night, once your data is in), then Revbell's alerts and your scripts, in the order you choose, on the uh_cats you choose. A script reads what the steps before it recommended with `context.recommendation_uh_cat_dates()`, and keeps, changes or withdraws it; for a uh_cat, grid type and night, the last step to set it wins. A script can also be the first step, or replace Revbell's alerts: [`occupancy_price.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/examples/occupancy_price.py) works alone, [`cents.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/examples/cents.py) and [`block_raise.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/examples/block_raise.py) correct the alerts. When it runs, and on which uh_cats, is never in the code: the same script works in any automation.

## What a script can do

- **What it reads and does:** [`context.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/context.py)
- **The fields of what it reads:** [`tables.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/tables.py)
- **What it raises on a change it cannot make:** [`errors.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/errors.py)
- **The whole Revbell API:** `context.api.call(...)`, see `Api` in [`context.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/context.py)
- **What it asks for:** [`params.py`](https://github.com/revbell-org/revbell-python/blob/main/src/revbell/params.py)
- **More scripts:** [`examples`](https://github.com/revbell-org/revbell-python/tree/main/src/revbell/examples), installed with the package in `revbell/examples`

Between reading and acting, everything is plain Python: numpy, pandas and scikit-learn are installed where the script runs, and `pd.DataFrame(context.bookings())` makes a table of any list. Your buy-ups still apply: pricing a reference uh_cat also moves those that follow it.

A script has 5 minutes. It reads everything you have through `context`, changes only the uh_cats of its automation, cannot send anything to your PMS by itself, and cannot go past your minimum and maximum prices.

## From 0.6

- `context.api.call(operation, reason, **params)`: what writes says why, as its second argument; the users read it to decide. Prices and restrictions are recommended with `set_price` and `set_restrictions`, never written through the API.

## From 0.5

- `Cell` is `UhCatDate` (a uh_cat on a night, for a grid type) and `YieldClassCell` is `UhCatYieldClassDate`.

## From 0.4

- `context.api.call(operation, **params)`: the whole public API of Revbell, the operations named as the Revbell MCP tools. What writes is proposed unless the automation allows it.

## From 0.3

- `notify(to, message)`: `to` is the email of one of your Revbell users, a Slack channel (`#revenue`) or a Slack member in private (`@marie`).

## From 0.1

- `@on.night`, `@on.bookings_updated` and `@on.schedule` are gone: name the function `handler`, and set when it runs in the automation.
- `chain_recommendation_uh_cat_dates()` is `recommendation_uh_cat_dates()`, `ChainRecommendationUhCatDate` is `RecommendationUhCatDate`, `Change.by_this_rule` is `Change.by_this_script`.

## License

[Apache 2.0](https://github.com/revbell-org/revbell-python/blob/main/LICENSE).
