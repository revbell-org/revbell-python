"""Keep the uh_type_nandc in order of price: each one costs more than the one below it.

Put it after a step that proposes prices, such as Revbell's alerts. Where a recommendation breaks the
order, it either raises the uh_type_nandc above, or withdraws the rise of the one below.
"""

from dataclasses import dataclass
from itertools import pairwise
from typing import Literal

from revbell import Context
from revbell.params import UhTypeNandcCode


@dataclass(frozen=True)
class Params:
    order: list[UhTypeNandcCode]
    """From the cheapest to the most expensive."""

    mode: Literal["push", "cancel"] = "push"
    """push: raise the one above. cancel: withdraw the rise of the one below."""

    gap: float = 1
    """The smallest difference in price between two of them."""


def handler(context: Context[Params]) -> None:
    order, gap = context.params.order, context.params.gap
    # From the bottom when pushing: a price pushed up is then the floor of the next one.
    pairs = list(pairwise(order))
    if context.params.mode == "cancel":
        pairs.reverse()
    for lower, higher in pairs:
        floor: dict[tuple, float] = {}
        for p in context.prices(uh_type_nandc=lower):
            property_grid_date = p.property, p.grid_type, p.occupation_date
            floor[property_grid_date] = max(p.amount + gap, floor.get(property_grid_date, 0))

        if context.params.mode == "push":
            for p in context.prices(uh_type_nandc=higher):
                minimum = floor.get((p.property, p.grid_type, p.occupation_date))
                if minimum is not None and p.amount < minimum:
                    context.set_price(p, minimum, reason=f"{higher} stays above {lower}")
            continue

        ceiling: dict[tuple, float] = {}
        for p in context.prices(uh_type_nandc=higher):
            property_grid_date = p.property, p.grid_type, p.occupation_date
            ceiling[property_grid_date] = min(
                p.amount - gap, ceiling.get(property_grid_date, p.amount - gap)
            )
        for p in context.recommendation_uh_cat_dates(uh_type_nandc=lower, type="price"):
            limit = ceiling.get((p.property, p.grid_type, p.occupation_date))
            is_rise = p.before is not None and p.after > p.before
            if is_rise and limit is not None and p.after > limit:
                context.cancel(p, reason=f"{lower} would cost as much as {higher}")
