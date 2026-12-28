"""Close a yield class as soon as few units are left."""

from dataclasses import dataclass

from revbell import Context
from revbell.params import YieldClassCode


@dataclass(frozen=True)
class Params:
    yield_class: YieldClassCode
    """The one to close."""

    below: int = 5
    """It closes when fewer units than this are left."""


def handler(context: Context[Params]) -> None:
    below = context.params.below
    almost_full = {
        (i.property, i.uh_cat, i.occupation_date)
        for i in context.inventory()
        if i.remaining < below
    }
    for level in context.availability(yield_class=context.params.yield_class):
        uh_cat_date = level.property, level.uh_cat, level.occupation_date
        if level.status != "closed" and uh_cat_date in almost_full:
            context.set_availability(
                level, status="closed", reason=f"Fewer than {below} units left"
            )
