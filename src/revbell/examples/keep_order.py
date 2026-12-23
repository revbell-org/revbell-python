"""Correct Revbell's alerts: one uh_cat stays cheaper than another."""

from dataclasses import dataclass

from revbell import Context, on
from revbell.params import UhCatCode


@dataclass(frozen=True)
class Params:
    lower: UhCatCode
    """The one that stays cheaper."""

    higher: UhCatCode
    """The one that stays more expensive."""

    gap: float = 1
    """The smallest difference in price."""


@on.night
def handler(context: Context[Params]) -> None:
    lower, higher = context.params.lower, context.params.higher
    lowest = {
        (p.property, p.grid_type, p.occupation_date): p.amount + context.params.gap
        for p in context.prices(uh_cat=lower)
    }
    for price in context.prices(uh_cat=higher):
        minimum = lowest.get((price.property, price.grid_type, price.occupation_date))
        if minimum is not None and price.amount < minimum:
            context.set_price(price, minimum, reason=f"{lower} stays cheaper than {higher}")
