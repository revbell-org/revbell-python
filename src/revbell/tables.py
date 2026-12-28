"""What a handler reads: every line is an object, whose fields are listed here.

- Names are those of the Revbell API. The app shows them with the words of your business:
    - `property`: Hotel, Camping, Show, Vessel...
    - `uh_cat`: Room Cat, Accommodation, Seat Category, Cabin...
    - `uh_type`: Room Type, Accommodation Type, Seat Type...
    - `uh_type_nandc`: the same followed by "Nancie", as in Room Type Nancie. The alerts are on it.
    - `grid_type`: Rate grid.
    - `yield_class`: Yield Class.
- `property`, `uh_cat`, `uh_type`, `uh_type_nandc` and `grid_type` are codes, the same everywhere.
  A uh_cat code is unique within its property only: always compare both.
- `occupation_date` is the night (or the day of the show, or of the sailing).
- Times are in Paris time, without a time zone.
- Prices include taxes. Revenues do not.
- Fields are added over time, never renamed or removed.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal

type Json = str | int | float | bool | None | list[Json] | dict[str, Json]
type AvailabilityStatus = Literal["open", "closed", "auto"]
type AlertType = Literal["price", "min_stay"]
type ChangeType = Literal[
    "price", "min_stay", "max_stay", "closed_to_arrival", "closed_to_departure"
]
type ChangeStatus = Literal[
    "waiting", "sending", "sent", "not_sent", "refused", "blocked", "failed", "replaced"
]


@dataclass(frozen=True, slots=True, kw_only=True)
class UhCatDate:
    """What a handler changes: a uh_cat on a night, for one grid type."""

    property: str
    uh_cat: str
    grid_type: str
    occupation_date: date


@dataclass(frozen=True, slots=True, kw_only=True)
class UhCatYieldClassDate:
    """What a handler opens and closes: a yield class of a uh_cat, on a date."""

    property: str
    uh_cat: str
    yield_class: str
    occupation_date: date


@dataclass(frozen=True, slots=True, kw_only=True)
class Property:
    """A hotel, a theatre, a ship."""

    property: str
    name: str
    currency: str


@dataclass(frozen=True, slots=True, kw_only=True)
class UhCat:
    """What is sold: a room, an accommodation, a seat category, a cabin."""

    property: str
    uh_cat: str
    name: str
    uh_type: str | None
    """Your own grouping: Room Type, Accommodation Type, Seat Type."""
    uh_type_nandc: str | None
    """The grouping Revbell works on: Room Type Nancie. Alerts and buy-ups are on it."""
    is_reference: bool
    """The one the others of its uh_type_nandc follow, through the buy-ups set in the app."""
    custom_fields: Mapping[str, Json] = field(hash=False)
    """What you know of the uh_cat that has no field of its own: its surface, its view. Empty when there is none."""


@dataclass(frozen=True, slots=True, kw_only=True)
class GridType:
    grid_type: str
    name: str
    is_main: bool
    """The one Revbell's alerts are computed on."""


@dataclass(frozen=True, slots=True, kw_only=True)
class YieldClass:
    """A price level opened and closed by quota, on ferries and cruises mostly."""

    yield_class: str
    name: str
    rank: int | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Inventory:
    """A uh_cat on a date."""

    property: str
    uh_cat: str
    uh_type: str | None
    uh_type_nandc: str | None
    occupation_date: date
    capacity: int
    out_of_order: int
    sold: float
    remaining: float
    """capacity - out_of_order - sold. Negative when overbooked."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Price(UhCatDate):
    """A price in place, or the one this run has set."""

    uh_type: str | None
    uh_type_nandc: str | None
    amount: float
    min_price: float | None
    """Revbell keeps the final price between the two. None: no limit."""
    max_price: float | None


@dataclass(frozen=True, slots=True, kw_only=True)
class PriceChange(UhCatDate):
    """A price as it was from `changed_at` until the next change."""

    amount: float
    changed_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class Restriction(UhCatDate):
    """The restrictions of a uh_cat on a night, for a grid type. None: not set."""

    min_stay: int | None
    max_stay: int | None
    closed_to_arrival: bool | None
    closed_to_departure: bool | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Booking:
    """One night of one booking: a stay of three nights is three rows."""

    booking_id: str
    property: str
    uh_cat: str
    occupation_date: date
    arrival: date
    departure: date
    booked_on: date
    units: float
    guests: int | None
    revenue: float
    channel: str | None
    segment: str | None
    country: str | None
    custom_fields: Mapping[str, Json] = field(hash=False)
    """What your PMS gives that has no field of its own. Empty when there is none."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Cancellation:
    """One night of one cancelled booking."""

    booking_id: str
    property: str
    uh_cat: str
    occupation_date: date
    arrival: date
    departure: date
    booked_on: date
    cancelled_on: date | None
    """None when the PMS does not give it."""
    units: float
    revenue: float
    channel: str | None
    segment: str | None
    country: str | None
    custom_fields: Mapping[str, Json] = field(hash=False)
    """What your PMS gives that has no field of its own. Empty when there is none."""


@dataclass(frozen=True, slots=True, kw_only=True)
class CompetitorPrice:
    """The latest known price of a competitor, for one of its rooms."""

    property: str
    competitor: str
    room: str
    occupation_date: date
    amount: float
    collected_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class Event:
    property: str
    name: str
    start: date
    end: date
    impact: str | None
    custom_fields: Mapping[str, Json] = field(hash=False)
    """What you know of the event that has no field of its own. Empty when there is none."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Forecast:
    """The final result Revbell expects for a uh_cat on a date, what is already sold included."""

    property: str
    uh_cat: str
    occupation_date: date
    units: float
    revenue: float
    demand: float
    """What would be sold with unlimited capacity."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Budget:
    property: str
    uh_cat: str
    occupation_date: date
    units: float
    revenue: float


@dataclass(frozen=True, slots=True, kw_only=True)
class Alert(UhCatDate):
    """A change Revbell recommends: exactly what accepting it in the app would send.

    In the app an alert is on a uh_type_nandc. Here it is one object per uh_cat and grid type.
    """

    uh_type: str | None
    uh_type_nandc: str | None
    type: AlertType
    before: float | None
    """What is in place. None: not set."""
    after: float
    """What the alert recommends."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Availability(UhCatYieldClassDate):
    """Whether a yield class is on sale, and for how many units."""

    status: AvailabilityStatus
    """auto: the PMS decides."""
    quota: int | None
    """None: not set."""


@dataclass(frozen=True, slots=True, kw_only=True)
class RecommendationUhCatDate(UhCatDate):
    """What the steps of the automation propose for a uh_cat, grid type and night, so far: not
    accepted nor sent yet.

    The automation is set in the app: Revbell's alerts, your scripts, in the order you chose. A step sees
    what the ones before it recommended, and keeps, changes or withdraws it.
    """

    uh_type: str | None
    uh_type_nandc: str | None
    type: ChangeType
    before: float | None
    """What is in place. None: not set. 0 or 1 for a closing."""
    after: float
    """What is recommended. 0 or 1 for a closing."""
    proposed_by: str
    """The step that recommended it first: "alerts" for Revbell's alerts, or the name of a script."""
    changed_by: str
    """The last step that changed it. The same as `proposed_by` when none did."""
    reason: str | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Change(UhCatDate):
    """A price or a restriction proposed earlier, and what became of it.

    Those of every origin are there: people, alerts, buy-ups and scripts.
    """

    type: ChangeType
    before: float | None
    after: float
    """0 or 1 for a closing."""
    status: ChangeStatus
    """waiting: for an approval. not_sent: kept in Revbell, which does not send to this PMS.
    refused: by a user. blocked: beyond a bound, or a closed property.
    failed: the PMS did not take it. replaced: by a later change, before it was sent."""
    made_at: datetime
    by_this_script: bool
    reason: str | None
