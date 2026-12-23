"""Lower the main grid type on the empty nights, except where a user refused it this month."""

from dataclasses import dataclass
from datetime import timedelta

from revbell import Context, on


@dataclass(frozen=True)
class Params:
    discount: float = 5
    """By how much to lower, in percent."""

    days: int = 14
    """Only the nights in the next so many days."""


@on.night
def handler(context: Context[Params]) -> None:
    month_ago = context.today - timedelta(days=30)
    refused = {
        (change.property, change.uh_cat, change.occupation_date)
        for change in context.changes(made_from=month_ago)
        if change.by_this_rule and change.status == "refused"
    }
    empty = {
        (i.property, i.uh_cat, i.occupation_date)
        for i in context.inventory(end=context.today + timedelta(days=context.params.days))
        if i.sold == 0
    }
    main = [g.grid_type for g in context.grid_types() if g.is_main]
    discount = context.params.discount
    for price in context.prices(grid_type=main):
        if (price.property, price.uh_cat, price.occupation_date) in empty - refused:
            context.set_price(
                price, round(price.amount * (1 - discount / 100)), reason="Nothing sold yet"
            )
