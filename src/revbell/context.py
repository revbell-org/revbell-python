"""What a handler can read and do.

Everything in between is plain Python: numpy, pandas and scikit-learn are installed.
"""

from collections.abc import MutableMapping, Sequence
from datetime import date
from typing import Protocol

from revbell.tables import (
    Alert,
    AlertType,
    Availability,
    AvailabilityStatus,
    Booking,
    Budget,
    Cancellation,
    Change,
    ChangeType,
    CompetitorPrice,
    Event,
    Forecast,
    GridType,
    Inventory,
    Json,
    Price,
    PriceChange,
    Property,
    RecommendationUhCatDate,
    Restriction,
    UhCat,
    UhCatDate,
    UhCatYieldClassDate,
    YieldClass,
)

type Codes = str | Sequence[str]


class Api(Protocol):
    """The public API of Revbell: the operations the Revbell MCP shows as tools."""

    def call(self, operation: str, reason: str = "", /, **params: Json) -> dict[str, Json]:
        """Calls an operation by its MCP tool name, with its params (path, query or body).

        What only reads runs at once: `{"status": 200, "data": ...}`. What writes says why, in
        words the users understand: they read it to decide. It runs only if the automation
        allows it without asking; otherwise it is proposed to them, and you get
        `{"proposed": <id>}`. In a test, nothing is written: `{"test": true, ...}`.

        Prices and restrictions are not sent this way: recommend them with `set_price` and
        `set_restrictions`.

        events = context.api.call("api_events_list", property=12)
        context.api.call(
            "api_events_create", "Bookings tripled around the fair",
            name="Fair", start="2027-03-01", ...,
        )
        """
        ...


class Context[P](Protocol):
    """Given to a handler by Revbell.

    Reading: every method returns a list of objects, whose fields are in `revbell.tables`.

    - Everything is returned by default. Filters such as `property`, `uh_type_nandc` or
      `grid_type` keep one code or several.
    - Each call reads the database: filter in the call rather than with an `if`, it is much faster,
      and do not call from inside a loop.
    - `start` and `end` are nights, from today on by default. Give a `start` to read the past, and
      an `end` with it for a large customer: years of bookings do not fit in memory.
    - Both ends of a period are included.

    Acting: nothing is sent while the handler runs. Its changes are checked once it is done
    (minimum and maximum prices), then approved by the user or sent, as set in the app. If it fails
    or runs for more than 5 minutes, none of its changes are kept.
    """

    @property
    def today(self) -> date:
        """The day of the run. Use it rather than the clock, so that a run can be replayed.

        yesterday = context.today - timedelta(days=1)
        """
        ...

    @property
    def params(self) -> P:
        """The settings of the script, set in the app: see `revbell.params` to declare them.

        order = context.params.order
        """
        ...

    @property
    def api(self) -> Api:
        """The whole public API of Revbell, for what the reads below do not give: see `Api`."""
        ...

    @property
    def state(self) -> MutableMapping[str, Json]:
        """What the script remembers from one run to the next. Not kept when the run fails.

        context.state["last_run"] = str(context.today)
        """
        ...

    # Read: what is sold

    def properties(self) -> list[Property]:
        """The properties: hotels, theatres, ships.

        names = {p.property: p.name for p in context.properties()}
        """
        ...

    def uh_cats(
        self,
        *,
        property: Codes | None = None,
        uh_type: Codes | None = None,
        uh_type_nandc: Codes | None = None,
    ) -> list[UhCat]:
        """The uh_cats: rooms, accommodations, seat categories, cabins.

        references = {(c.property, c.uh_cat) for c in context.uh_cats() if c.is_reference}
        """
        ...

    def grid_types(self) -> list[GridType]:
        """The grid types ("Rate grid" in the app) prices are set on.

        main = next(r.grid_type for r in context.grid_types() if r.is_main)
        """
        ...

    def yield_classes(self) -> list[YieldClass]:
        """The yield classes, for the customers who sell by quota.

        ranked = sorted(context.yield_classes(), key=lambda y: y.rank or 0)
        """
        ...

    # Read: where we stand

    def inventory(
        self,
        *,
        property: Codes | None = None,
        uh_cat: Codes | None = None,
        uh_type: Codes | None = None,
        uh_type_nandc: Codes | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Inventory]:
        """What is sold and what is left, per uh_cat and date.

        full = [i for i in context.inventory() if i.remaining <= 0]
        """
        ...

    def prices(
        self,
        *,
        property: Codes | None = None,
        uh_cat: Codes | None = None,
        uh_type: Codes | None = None,
        uh_type_nandc: Codes | None = None,
        grid_type: Codes | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Price]:
        """The prices as they would be if the automation stopped here: in place, with what the steps
        before this script recommended, and what this run has set so far.

        The buy-ups of the prices set are not in yet: Revbell applies them once the handler is
        done.

        What this script changed earlier today is left out, so a script that runs several times a day
        always starts from the same price: +10 stays +10.

        Every grid type is returned. To let the others follow the main one through your buy-ups,
        read and price the main one only:

        main = [r.grid_type for r in context.grid_types() if r.is_main]
        prices = context.prices(grid_type=main)
        weekend = [p for p in prices if p.occupation_date.weekday() in (4, 5)]
        """
        ...

    def restrictions(
        self,
        *,
        property: Codes | None = None,
        uh_cat: Codes | None = None,
        uh_type: Codes | None = None,
        uh_type_nandc: Codes | None = None,
        grid_type: Codes | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Restriction]:
        """The restrictions as they would be if the automation stopped here, like `prices()`.

        long_stays = [r for r in context.restrictions() if (r.min_stay or 1) >= 3]
        """
        ...

    def bookings(
        self,
        *,
        property: Codes | None = None,
        uh_cat: Codes | None = None,
        uh_type: Codes | None = None,
        uh_type_nandc: Codes | None = None,
        start: date | None = None,
        end: date | None = None,
        booked_from: date | None = None,
        booked_to: date | None = None,
    ) -> list[Booking]:
        """The bookings your KPIs count as sold, one object per night.

        Cancelled ones are in `cancellations()`, and those not confirmed yet in `options()`.

        `booked_from` and `booked_to` keep the bookings made between two days.

        yesterday = context.today - timedelta(days=1)
        new = context.bookings(booked_from=yesterday, booked_to=yesterday)
        """
        ...

    def options(
        self,
        *,
        property: Codes | None = None,
        uh_cat: Codes | None = None,
        uh_type: Codes | None = None,
        uh_type_nandc: Codes | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Booking]:
        """The bookings on option: they hold a place, and are not sold yet.

        waiting = sum(o.units for o in context.options(property="PARIS"))
        """
        ...

    def cancellations(
        self,
        *,
        property: Codes | None = None,
        uh_cat: Codes | None = None,
        uh_type: Codes | None = None,
        uh_type_nandc: Codes | None = None,
        start: date | None = None,
        end: date | None = None,
        cancelled_from: date | None = None,
        cancelled_to: date | None = None,
    ) -> list[Cancellation]:
        """The cancelled bookings, one object per night.

        `cancelled_from` and `cancelled_to` keep those cancelled between two days, and leave out
        those whose PMS does not give the day.

        lost = sum(c.revenue for c in context.cancellations(cancelled_from=context.today))
        """
        ...

    def price_history(
        self,
        *,
        property: Codes | None = None,
        uh_cat: Codes | None = None,
        uh_type: Codes | None = None,
        uh_type_nandc: Codes | None = None,
        grid_type: Codes | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[PriceChange]:
        """Every price a uh_cat has had on a night for a grid type, the current one included.

        last_year = context.price_history(start=date(2026, 7, 1), end=date(2026, 7, 31))
        """
        ...

    def availability(
        self,
        *,
        property: Codes | None = None,
        uh_cat: Codes | None = None,
        uh_type: Codes | None = None,
        uh_type_nandc: Codes | None = None,
        yield_class: Codes | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Availability]:
        """Which yield classes are open, with the changes this run has made so far.

        closed = [a for a in context.availability() if a.status == "closed"]
        """
        ...

    def changes(
        self,
        *,
        property: Codes | None = None,
        uh_cat: Codes | None = None,
        uh_type: Codes | None = None,
        uh_type_nandc: Codes | None = None,
        grid_type: Codes | None = None,
        start: date | None = None,
        end: date | None = None,
        made_from: date | None = None,
        made_to: date | None = None,
    ) -> list[Change]:
        """The changes proposed before this run, and what became of them.

        `made_from` and `made_to` keep those made between two days.

        refused = [c for c in context.changes() if c.by_this_script and c.status == "refused"]
        """
        ...

    # Read: the market and the goals

    def competitors(
        self, *, property: Codes | None = None, start: date | None = None, end: date | None = None
    ) -> list[CompetitorPrice]:
        """The latest known prices of the competitors followed for each property.

        amounts = [c.amount for c in context.competitors(property="PARIS", start=day, end=day)]
        """
        ...

    def events(
        self, *, property: Codes | None = None, start: date | None = None, end: date | None = None
    ) -> list[Event]:
        """The events with at least one day in the period.

        fairs = [e for e in context.events() if e.impact == "high"]
        """
        ...

    def forecasts(
        self,
        *,
        property: Codes | None = None,
        uh_cat: Codes | None = None,
        uh_type: Codes | None = None,
        uh_type_nandc: Codes | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Forecast]:
        """The final result Revbell expects, per uh_cat and date.

        busy = [f for f in context.forecasts() if f.demand > 50]
        """
        ...

    def budgets(
        self,
        *,
        property: Codes | None = None,
        uh_cat: Codes | None = None,
        uh_type: Codes | None = None,
        uh_type_nandc: Codes | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Budget]:
        """The goals set in the app, per uh_cat and date.

        goal = sum(b.revenue for b in context.budgets(property="PARIS"))
        """
        ...

    def alerts(
        self,
        *,
        property: Codes | None = None,
        uh_cat: Codes | None = None,
        uh_type: Codes | None = None,
        uh_type_nandc: Codes | None = None,
        grid_type: Codes | None = None,
        type: AlertType | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Alert]:
        """What Revbell's alerts recommend: computed every night, whether or not they are a step of
        your automation. To correct what is recommended, read `recommendation_uh_cat_dates()` instead.

        for alert in context.alerts(uh_type_nandc="DOUBLE", type="price"):
            is_rise = alert.before is not None and alert.after > alert.before
        """
        ...

    def recommendation_uh_cat_dates(
        self,
        *,
        property: Codes | None = None,
        uh_cat: Codes | None = None,
        uh_type: Codes | None = None,
        uh_type_nandc: Codes | None = None,
        grid_type: Codes | None = None,
        type: ChangeType | Sequence[ChangeType] | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[RecommendationUhCatDate]:
        """What the automation proposes so far: the steps before this script, then this run.

        Empty for the first step. After Revbell's alerts, their prices and minimum stays are here.

        for p in context.recommendation_uh_cat_dates(type="price"):
            if p.changed_by != "block_raise":
                context.set_price(p, p.after - 0.01, reason="Ends in .99")
        """
        ...

    # Act on a uh_cat, a grid type and a night: a `Price`, a `Restriction`, a
    # `RecommendationUhCatDate` or an `Alert` says which; `UhCatDate(...)` names any other.

    def set_price(self, uh_cat_date: UhCatDate, amount: float, *, reason: str) -> None:
        """Propose a price, taxes included. It replaces what the steps before recommended: the last
        step to set it, for this uh_cat, grid type and night, wins.

        Same as typing it in the calendar: on the reference of a uh_type_nandc, your buy-ups move
        the uh_cats that follow it; on any other, only that one changes. The grid types that follow
        move in both cases. A price the handler sets itself is never replaced by a buy-up.

        A price beyond the minimum or the maximum is brought back to it. `InvalidChange` is raised
        for a price that is not a positive number, a uh_cat that is not for sale or a past date.

        context.set_price(price, price.amount * 1.1, reason="Weekend")
        """
        ...

    def set_restrictions(
        self,
        uh_cat_date: UhCatDate,
        *,
        min_stay: int | None = None,
        max_stay: int | None = None,
        closed_to_arrival: bool | None = None,
        closed_to_departure: bool | None = None,
        reason: str,
    ) -> None:
        """Propose restrictions. One left out is not changed.

        `InvalidChange` is raised for a stay below 1, a minimum above the maximum, a uh_cat that is
        not for sale or a past date.

        context.set_restrictions(price, min_stay=2, reason="Weekend")
        """
        ...

    def set_availability(
        self,
        uh_cat_yield_class_date: UhCatYieldClassDate,
        *,
        status: AvailabilityStatus | None = None,
        quota: int | None = None,
        reason: str,
    ) -> None:
        """Propose to open or close a yield class, or a quota. One left out is not changed.

        `InvalidChange` is raised for a quota below 0, a uh_cat that is not for sale or a past
        date.

        for level in context.availability(yield_class="PROMO"):
            context.set_availability(level, status="closed", reason="Almost full")
        """
        ...

    def cancel(self, uh_cat_date: UhCatDate | UhCatYieldClassDate, *, reason: str) -> None:
        """Withdraw what is recommended for a uh_cat, grid type and night, by the steps before or
        by this run: what is in place stays. The users see it withdrawn, with the reason.

        A `RecommendationUhCatDate` or an `Alert` withdraws its type only, a `Price` the price, a
        `Restriction` the restrictions, and a `UhCatDate` all of them. Only this uh_cat is
        concerned, not those that follow it. A `UhCatYieldClassDate` only undoes the availability
        this run set: yield classes are not recommended yet.

        for p in context.recommendation_uh_cat_dates(property="PARIS"):
            context.cancel(p, reason="Prices are frozen in Paris")
        """
        ...

    def notify(self, to: str, message: str) -> None:
        """Send a message once the run has succeeded, to one of:

        - the email of one of your Revbell users;
        - a channel of your Slack (`#revenue`), once the Revbell app is installed in it;
        - a member of your Slack, in private (`@marie`: their user name, display name or id).

        A run that fails sends nothing.

        context.notify("marie@hotel.fr", "12 dates above 95% occupancy")
        context.notify("#revenue", "A group below its price")
        """
        ...
