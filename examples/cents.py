"""End the recommended prices in .99, one cent below.

Put it after a step that proposes prices, such as Revbell's alerts.
"""

from revbell import Context, on


@on.night
def handler(context: Context) -> None:
    for p in context.chain_recommendation_uh_cat_dates(type="price"):
        if round(p.after % 1, 2) != 0.99:
            context.set_price(p, p.after - 0.01, reason="Ends in .99")
