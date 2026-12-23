"""Stay below the cheapest competitor, on the main grid type, while units are left to sell."""

from dataclasses import dataclass

from revbell import Context, on


@dataclass(frozen=True)
class Params:
    discount: float = 5
    """How far below the cheapest competitor, in percent."""


@on.night
def handler(context: Context[Params]) -> None:
    discount = context.params.discount
    cheapest: dict[tuple, float] = {}
    for competitor in context.competitors():
        night = competitor.property, competitor.occupation_date
        cheapest[night] = min(competitor.amount, cheapest.get(night, competitor.amount))

    main = [g.grid_type for g in context.grid_types() if g.is_main]
    available = {
        (i.property, i.uh_cat, i.occupation_date) for i in context.inventory() if i.remaining > 0
    }

    for price in context.prices(grid_type=main):
        market = cheapest.get((price.property, price.occupation_date))
        is_available = (price.property, price.uh_cat, price.occupation_date) in available
        if market is not None and is_available:
            amount = round(market * (1 - discount / 100))
            context.set_price(price, amount, reason=f"{discount}% below the market")
