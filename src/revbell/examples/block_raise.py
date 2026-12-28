"""Withdraw a recommended rise that puts a uh_type_nandc above the next one, when it has fewer units.

Put it after a step that proposes prices, such as Revbell's alerts.
"""

from collections import defaultdict
from dataclasses import dataclass
from itertools import pairwise

from revbell import Context
from revbell.params import UhTypeNandcCode


@dataclass(frozen=True)
class Params:
    order: list[UhTypeNandcCode]
    """From the cheapest to the most expensive."""


def handler(context: Context[Params]) -> None:
    order = context.params.order
    capacity = defaultdict[tuple, int](int)
    for i in context.inventory(uh_type_nandc=order):
        capacity[i.property, i.uh_type_nandc, i.occupation_date] += i.capacity

    # From the top: a rise withdrawn on the middle one counts when the cheapest is compared with it.
    for lower, higher in reversed(list(pairwise(order))):
        cheapest: dict[tuple, float] = {}
        for p in context.prices(uh_type_nandc=higher):
            property_grid_date = p.property, p.grid_type, p.occupation_date
            cheapest[property_grid_date] = min(p.amount, cheapest.get(property_grid_date, p.amount))

        rises = [
            p
            for p in context.recommendation_uh_cat_dates(uh_type_nandc=lower, type="price")
            if p.before is not None and p.after > p.before
        ]
        too_high = set()
        for rise in rises:
            property, day = rise.property, rise.occupation_date
            limit = cheapest.get((property, rise.grid_type, day))
            is_smaller = capacity[property, lower, day] < capacity[property, higher, day]
            if limit is not None and rise.after >= limit and is_smaller:
                too_high.add((property, day))

        # The whole uh_type_nandc keeps its prices, not only the uh_cat in conflict.
        for rise in rises:
            if (rise.property, rise.occupation_date) in too_high:
                context.cancel(rise, reason=f"{lower} would cost more than {higher}")
