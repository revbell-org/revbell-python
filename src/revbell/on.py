"""When a handler runs.

Where it runs in the chain of the night (after Revbell's alerts, before another rule) and on
which properties are set in the app, not here: the same rule works anywhere.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import time
from typing import Any

from revbell.context import Context
from revbell.params import Dataclass, params_class

type HandlerFunction = Callable[[Context[Any]], None]


@dataclass(frozen=True)
class Night:
    pass


@dataclass(frozen=True)
class BookingsUpdated:
    pass


@dataclass(frozen=True)
class Schedule:
    at: time


type Trigger = Night | BookingsUpdated | Schedule


@dataclass(frozen=True)
class Handler:
    function: HandlerFunction
    trigger: Trigger
    params: type[Dataclass] | None


# Filled when the customer's file is imported; Revbell runs what it finds here.
HANDLERS: list[Handler] = []


def _register(function: HandlerFunction, trigger: Trigger) -> HandlerFunction:
    HANDLERS.append(Handler(function, trigger, params_class(function)))
    return function


def night(function: HandlerFunction) -> HandlerFunction:
    """Run once a night, when the data of the day before is in, at its place in the chain.

    The run starts from the prices in place and what the steps before it recommended: see
    `chain_recommendation_uh_cat_dates()`. What it sets replaces their recommendations, `cancel` withdraws them.
    """
    return _register(function, Night())


def bookings_updated(function: HandlerFunction) -> HandlerFunction:
    """Run during the day, each time new bookings or cancellations come in.

    For the properties whose PMS allows it. `bookings()` and `inventory()` are then up to date;
    `alerts()`, `forecasts()` and `competitors()` are still those of the night.
    """
    return _register(function, BookingsUpdated())


def schedule(at: str) -> Callable[[HandlerFunction], HandlerFunction]:
    """Run every day at this time, "HH:MM" in Paris time. Repeat it to run several times a day.

    What was read last is used: the bookings of the night, unless the PMS sends them in the day.
    """
    trigger = Schedule(time.fromisoformat(at))

    def register(function: HandlerFunction) -> HandlerFunction:
        return _register(function, trigger)

    return register
