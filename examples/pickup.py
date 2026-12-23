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
