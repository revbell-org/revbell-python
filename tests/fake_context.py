from collections.abc import MutableMapping
from dataclasses import replace
from datetime import date
from typing import Any

from revbell import tables
from revbell.tables import Json


class FakeApi:
    """Records the calls, and proposes every one."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict[str, Json]]] = []

    def call(self, operation: str, reason: str = "", /, **params: Json) -> dict[str, Json]:
        self.calls.append((operation, reason, params))
        return {"proposed": len(self.calls)}


# Enough of a context to run the examples: the lists given, and what the handler does to them.
# No buy-up, and no filter but those `_filtered` knows.
class FakeContext:
    def __init__(self, today: date, **lists: list[Any]) -> None:
        self.today = today
        self.params: Any = None
        self.state: MutableMapping[str, Json] = {}
        self.api = FakeApi()
        self.messages: list[str] = []
        self._lists = lists
        self._in_place = dict(lists)
        # What the steps before recommended, then this run: prices only.
        self._recommendations = {_key(p): p for p in lists.get("recommendation_uh_cat_dates", [])}
        for recommendation in self._recommendations.values():
            self._set("prices", recommendation, amount=recommendation.after)

    def properties(self) -> list[tables.Property]:
        return self._lists["properties"]

    def uh_cats(self, **_: Any) -> list[tables.UhCat]:
        return self._lists["uh_cats"]

    def grid_types(self) -> list[tables.GridType]:
        return self._lists["grid_types"]

    def yield_classes(self) -> list[tables.YieldClass]:
        return self._lists["yield_classes"]

    def availability(self, **_: Any) -> list[tables.Availability]:
        return list(self._lists["availability"])

    def changes(self, **_: Any) -> list[tables.Change]:
        return self._lists["changes"]

    def inventory(self, **filters: Any) -> list[tables.Inventory]:
        return _filtered(self._lists["inventory"], filters)

    def prices(self, **filters: Any) -> list[tables.Price]:
        return _filtered(self._lists["prices"], filters)

    def restrictions(self, **_: Any) -> list[tables.Restriction]:
        return list(self._lists["restrictions"])

    def bookings(
        self, *, booked_from: date | None = None, booked_to: date | None = None, **_: Any
    ) -> list[tables.Booking]:
        first, last = booked_from or date.min, booked_to or date.max
        return [b for b in self._lists["bookings"] if first <= b.booked_on <= last]

    def options(self, **_: Any) -> list[tables.Booking]:
        return self._lists["options"]

    def cancellations(self, **_: Any) -> list[tables.Cancellation]:
        return self._lists["cancellations"]

    def price_history(self, **_: Any) -> list[tables.PriceChange]:
        return self._lists["price_history"]

    def competitors(self, **_: Any) -> list[tables.CompetitorPrice]:
        return self._lists["competitors"]

    def events(self, **_: Any) -> list[tables.Event]:
        return self._lists["events"]

    def forecasts(self, **_: Any) -> list[tables.Forecast]:
        return self._lists["forecasts"]

    def budgets(self, **_: Any) -> list[tables.Budget]:
        return self._lists["budgets"]

    def alerts(self, **filters: Any) -> list[tables.Alert]:
        return _filtered(self._lists["alerts"], filters)

    def recommendation_uh_cat_dates(self, **filters: Any) -> list[tables.RecommendationUhCatDate]:
        return _filtered(list(self._recommendations.values()), filters)

    def set_price(self, uh_cat_date: tables.UhCatDate, amount: float, *, reason: str) -> None:
        self._set("prices", uh_cat_date, amount=amount)
        price = next(p for p in self._in_place["prices"] if _key(p) == _key(uh_cat_date))
        earlier = self._recommendations.get(_key(uh_cat_date))
        self._recommendations[_key(uh_cat_date)] = tables.RecommendationUhCatDate(
            property=uh_cat_date.property,
            uh_cat=uh_cat_date.uh_cat,
            uh_type=price.uh_type,
            uh_type_nandc=price.uh_type_nandc,
            grid_type=uh_cat_date.grid_type,
            occupation_date=uh_cat_date.occupation_date,
            type="price",
            before=price.amount,
            after=amount,
            proposed_by=earlier.proposed_by if earlier else "this script",
            changed_by="this script",
            reason=reason,
        )

    def set_restrictions(
        self, uh_cat_date: tables.UhCatDate, *, reason: str, **values: Any
    ) -> None:
        self._set("restrictions", uh_cat_date, **values)

    def set_availability(
        self, uh_cat_yield_class_date: tables.UhCatYieldClassDate, *, reason: str, **values: Any
    ) -> None:
        given = {field: value for field, value in values.items() if value is not None}
        self._lists["availability"] = [
            replace(a, **given)
            if (a.property, a.uh_cat, a.yield_class, a.occupation_date)
            == (
                uh_cat_yield_class_date.property,
                uh_cat_yield_class_date.uh_cat,
                uh_cat_yield_class_date.yield_class,
                uh_cat_yield_class_date.occupation_date,
            )
            else a
            for a in self._lists["availability"]
        ]

    # Prices only.
    def cancel(
        self, uh_cat_date: tables.UhCatDate | tables.UhCatYieldClassDate, *, reason: str
    ) -> None:
        assert isinstance(uh_cat_date, tables.UhCatDate)
        before = next(p.amount for p in self._in_place["prices"] if _key(p) == _key(uh_cat_date))
        self._set("prices", uh_cat_date, amount=before)
        self._recommendations.pop(_key(uh_cat_date), None)

    def notify(self, to: str, message: str) -> None:
        self.messages.append(message)

    def _set(self, name: str, uh_cat_date: tables.UhCatDate, **values: Any) -> None:
        rows = self._lists[name]
        self._lists[name] = [
            replace(r, **values) if _key(r) == _key(uh_cat_date) else r for r in rows
        ]


def _filtered(rows: list[Any], filters: dict[str, Any]) -> list[Any]:
    known = {"uh_cat", "uh_type_nandc", "type"} & filters.keys()
    wanted = {f: [v] if isinstance(v := filters[f], str) else v for f in known}
    return [r for r in rows if all(getattr(r, f) in codes for f, codes in wanted.items())]


def _key(uh_cat_date: tables.UhCatDate) -> tuple[str, str, str, date]:
    return (
        uh_cat_date.property,
        uh_cat_date.uh_cat,
        uh_cat_date.grid_type,
        uh_cat_date.occupation_date,
    )
