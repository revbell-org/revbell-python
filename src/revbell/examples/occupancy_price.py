"""Price from the occupancy of the property: a start price, then a step for every 10 points more.

With start 100 and step 10: up to 19% occupancy 100, from 20% 110, from 30% 120...
"""

from collections import defaultdict
from dataclasses import dataclass

from revbell import Context, on


@dataclass(frozen=True)
class Params:
    start: float = 100
    """The price below 20% occupancy."""

    step: float = 10
    """Added for every 10 points of occupancy from 20%."""


@on.night
def handler(context: Context[Params]) -> None:
    sold = defaultdict[tuple, float](float)
    capacity = defaultdict[tuple, float](float)
    for i in context.inventory():
        sold[i.property, i.occupation_date] += i.sold
        capacity[i.property, i.occupation_date] += i.capacity

    # The other grid types follow the main one through the buy-ups.
    main = [g.grid_type for g in context.grid_types() if g.is_main]
    start, step = context.params.start, context.params.step
    for price in context.prices(grid_type=main):
        night = price.property, price.occupation_date
        if capacity[night] > 0:
            occupancy = sold[night] / capacity[night]
            tens = max(0, int(occupancy * 10 + 1e-9) - 1)
            context.set_price(price, start + tens * step, reason=f"{occupancy:.0%} occupancy")
