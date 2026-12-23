import unittest
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

from fake_context import FakeContext

import revbell
from revbell import Context, on, rule
from revbell.tables import (
    Availability,
    Booking,
    ChainRecommendationUhCatDate,
    Change,
    CompetitorPrice,
    Event,
    GridType,
    Inventory,
    Price,
    Restriction,
    UhCat,
    YieldClass,
)

# Installed with the package, where a customer finds them too.
_EXAMPLES = Path(revbell.__file__).parent / "examples"
_TODAY = date(2027, 1, 10)
_NIGHT, _OTHER_NIGHT = date(2027, 2, 1), date(2027, 2, 2)


def _load(name: str, context: FakeContext, **params: Any) -> on.Handler:
    loaded = rule.load(_EXAMPLES / f"{name}.py")
    context.params = rule.read_params(loaded, params, context)
    return loaded.handlers[0]


def _price(uh_cat: str, price: float, day: date = _NIGHT) -> Price:
    return Price(
        property="P",
        uh_cat=uh_cat,
        uh_type=None,
        uh_type_nandc=uh_cat,
        grid_type="BAR",
        occupation_date=day,
        amount=price,
        min_price=None,
        max_price=None,
    )


# A price the alerts recommended, as the step before the rule left it.
def _recommendation(uh_cat: str, before: float, after: float) -> ChainRecommendationUhCatDate:
    return ChainRecommendationUhCatDate(
        property="P",
        uh_cat=uh_cat,
        uh_type=None,
        uh_type_nandc=uh_cat,
        grid_type="BAR",
        occupation_date=_NIGHT,
        type="price",
        before=before,
        after=after,
        proposed_by="alerts",
        changed_by="alerts",
        reason=None,
    )


def _uh_cats(*codes: str) -> list[UhCat]:
    return [
        UhCat(
            property="P",
            uh_cat=code,
            name=code,
            uh_type=None,
            uh_type_nandc=code,
            is_reference=True,
            custom_fields={},
        )
        for code in codes
    ]


def _booking(booked_on: date, units: float, day: date) -> Booking:
    return Booking(
        booking_id="1",
        property="P",
        uh_cat="A",
        occupation_date=day,
        arrival=day,
        departure=day,
        booked_on=booked_on,
        units=units,
        guests=2,
        revenue=100,
        channel=None,
        segment=None,
        country=None,
        custom_fields={},
    )


def _competitor(price: float) -> CompetitorPrice:
    return CompetitorPrice(
        property="P",
        competitor="C",
        room="Double",
        occupation_date=_NIGHT,
        amount=price,
        collected_at=datetime(2027, 1, 9),
    )


def _inventory(uh_cat: str, remaining: float, capacity: int = 10) -> Inventory:
    return Inventory(
        property="P",
        uh_cat=uh_cat,
        uh_type=None,
        uh_type_nandc=uh_cat,
        occupation_date=_NIGHT,
        capacity=capacity,
        out_of_order=0,
        sold=capacity - remaining,
        remaining=remaining,
    )


def _restriction(day: date) -> Restriction:
    return Restriction(
        property="P",
        uh_cat="A",
        grid_type="BAR",
        occupation_date=day,
        min_stay=1,
        max_stay=None,
        closed_to_arrival=None,
        closed_to_departure=None,
    )


def _prices(context: FakeContext) -> list[float]:
    return [price.amount for price in context.prices()]


class ExamplesTest(unittest.TestCase):
    def test_the_fake_context_is_a_context(self) -> None:
        context: Context = FakeContext(_TODAY)
        self.assertEqual(context.today, _TODAY)

    def test_every_method_says_what_it_does(self) -> None:
        for name, member in vars(Context).items():
            if not name.startswith("_"):
                self.assertTrue(member.__doc__, name)

    def test_pickup(self) -> None:
        yesterday, before = date(2027, 1, 9), date(2027, 1, 8)
        context = FakeContext(
            _TODAY,
            bookings=[
                _booking(yesterday, 11, _NIGHT),
                _booking(yesterday, 10, _OTHER_NIGHT),
                _booking(before, 50, _OTHER_NIGHT),
                _booking(_TODAY, 50, _OTHER_NIGHT),
            ],
            grid_types=[GridType(grid_type="BAR", name="Flexible", is_main=True)],
            prices=[_price("A", 100), _price("B", 150), _price("A", 100, _OTHER_NIGHT)],
        )
        _load("pickup", context, units=10, step=10).function(context)
        self.assertEqual(_prices(context), [110, 160, 100])

    def test_keep_order_starts_from_the_recommendations(self) -> None:
        context = FakeContext(
            _TODAY,
            uh_cats=_uh_cats("A", "B"),
            chain_recommendation_uh_cat_dates=[_recommendation("A", 100, 155)],
            prices=[_price("A", 100), _price("B", 150), _price("B", 90, _OTHER_NIGHT)],
        )
        handler = _load("keep_order", context, lower="A", higher="B")
        self.assertEqual(handler.trigger, on.Night())
        handler.function(context)
        self.assertEqual(_prices(context), [155, 156, 90])

    def _block_raise(
        self, recommendations: list[ChainRecommendationUhCatDate], capacities: dict[str, int]
    ) -> list[float]:
        context = FakeContext(
            _TODAY,
            uh_cats=_uh_cats("A", "B", "C"),
            inventory=[_inventory(c, 0, capacity) for c, capacity in capacities.items()],
            chain_recommendation_uh_cat_dates=recommendations,
            prices=[_price("A", 100), _price("B", 150), _price("C", 200)],
        )
        _load("block_raise", context, order=["A", "B", "C"]).function(context)
        return _prices(context)

    def test_block_raise_withdraws_the_rise_of_the_smaller_group(self) -> None:
        rise = [_recommendation("A", 100, 160)]
        self.assertEqual(self._block_raise(rise, {"A": 5, "B": 10, "C": 10}), [100, 150, 200])
        self.assertEqual(self._block_raise(rise, {"A": 10, "B": 5, "C": 10}), [160, 150, 200])

    def test_block_raise_keeps_a_rise_without_conflict(self) -> None:
        rises = [_recommendation("A", 100, 160), _recommendation("B", 150, 170)]
        self.assertEqual(self._block_raise(rises, {"A": 5, "B": 10, "C": 20}), [160, 170, 200])

    def test_block_raise_counts_the_rises_it_withdraws(self) -> None:
        rises = [_recommendation("A", 100, 160), _recommendation("B", 150, 210)]
        self.assertEqual(self._block_raise(rises, {"A": 5, "B": 10, "C": 20}), [100, 150, 200])

    def test_cents_ends_the_recommendations_in_99(self) -> None:
        context = FakeContext(
            _TODAY,
            chain_recommendation_uh_cat_dates=[
                _recommendation("A", 100, 160),
                _recommendation("B", 150, 149.99),
            ],
            prices=[_price("A", 100), _price("B", 150), _price("C", 200)],
        )
        _load("cents", context).function(context)
        self.assertEqual(_prices(context), [159.99, 149.99, 200])
        self.assertEqual(
            [p.changed_by for p in context.chain_recommendation_uh_cat_dates()],
            ["this rule", "alerts"],
        )

    def test_occupancy_price(self) -> None:
        context = FakeContext(
            _TODAY,
            grid_types=[GridType(grid_type="BAR", name="Flexible", is_main=True)],
            inventory=[_inventory("A", 7, 10), _inventory("B", 9, 10)],
            prices=[_price("A", 80), _price("B", 80)],
        )
        _load("occupancy_price", context).function(context)
        # 4 sold out of 20: 20%, the first step.
        self.assertEqual(_prices(context), [110, 110])

    def _uh_type_order(self, mode: str) -> list[float]:
        context = FakeContext(
            _TODAY,
            uh_cats=_uh_cats("A", "B", "C"),
            chain_recommendation_uh_cat_dates=[_recommendation("A", 100, 160)],
            prices=[_price("A", 100), _price("B", 150), _price("C", 200)],
        )
        _load("uh_type_order", context, order=["A", "B", "C"], mode=mode).function(context)
        return _prices(context)

    def test_uh_type_order_pushes_the_ones_above(self) -> None:
        self.assertEqual(self._uh_type_order("push"), [160, 161, 200])

    def test_uh_type_order_withdraws_the_rise_below(self) -> None:
        self.assertEqual(self._uh_type_order("cancel"), [100, 150, 200])

    def test_competitors(self) -> None:
        context = FakeContext(
            _TODAY,
            competitors=[_competitor(200), _competitor(120)],
            grid_types=[GridType(grid_type="BAR", name="Flexible", is_main=True)],
            inventory=[_inventory("A", 2), _inventory("B", 0)],
            prices=[_price("A", 100), _price("B", 150)],
        )
        _load("competitors", context).function(context)
        self.assertEqual(_prices(context), [114, 150])

    def test_close_promo_runs_night_and_day(self) -> None:
        def promo(uh_cat: str) -> Availability:
            return Availability(
                property="P",
                uh_cat=uh_cat,
                yield_class="PROMO",
                occupation_date=_NIGHT,
                status="open",
                quota=3,
            )

        context = FakeContext(
            _TODAY,
            yield_classes=[YieldClass(yield_class="PROMO", name="Promo", rank=1)],
            inventory=[_inventory("A", 4), _inventory("B", 5)],
            availability=[promo("A"), promo("B")],
        )
        handler = _load("close_promo", context, yield_class="PROMO")
        self.assertEqual({h.trigger for h in on.HANDLERS}, {on.Night(), on.BookingsUpdated()})
        handler.function(context)
        self.assertEqual([a.status for a in context.availability()], ["closed", "open"])
        self.assertEqual([a.quota for a in context.availability()], [3, 3])

    def test_step_back_leaves_what_was_refused(self) -> None:
        refused = Change(
            property="P",
            uh_cat="B",
            grid_type="BAR",
            occupation_date=_NIGHT,
            type="price",
            before=150,
            after=142,
            status="refused",
            made_at=datetime(2027, 1, 5),
            by_this_rule=True,
            reason="Nothing sold yet",
        )
        context = FakeContext(
            _TODAY,
            changes=[refused],
            inventory=[_inventory("A", 10), _inventory("B", 10), _inventory("C", 9)],
            grid_types=[GridType(grid_type="BAR", name="Flexible", is_main=True)],
            prices=[_price("A", 100), _price("B", 150), _price("C", 200)],
        )
        _load("step_back", context).function(context)
        self.assertEqual(_prices(context), [95, 150, 200])

    def test_event_stay_notifies_once(self) -> None:
        event = Event(
            property="P", name="Fair", start=_NIGHT, end=_NIGHT, impact="high", custom_fields={}
        )
        context = FakeContext(
            _TODAY,
            events=[event],
            restrictions=[_restriction(_NIGHT), _restriction(_OTHER_NIGHT)],
        )
        handler = _load("event_stay", context)
        self.assertEqual(handler.trigger, on.Schedule(time(7)))
        handler.function(context)
        handler.function(context)
        self.assertEqual([r.min_stay for r in context.restrictions()], [3, 1])
        self.assertEqual(len(context.messages), 1)


if __name__ == "__main__":
    unittest.main()
