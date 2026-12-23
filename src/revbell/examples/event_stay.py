"""Ask for a minimum stay during the events with a high impact, and tell the team about the new ones."""

from dataclasses import dataclass

from revbell import Context, on


@dataclass(frozen=True)
class Params:
    min_stay: int = 3
    """In nights."""


@on.schedule("07:00")
def handler(context: Context[Params]) -> None:
    min_stay = context.params.min_stay
    events = [event for event in context.events() if event.impact == "high"]
    for night in context.restrictions():
        if any(
            e.property == night.property and e.start <= night.occupation_date <= e.end
            for e in events
        ):
            context.set_restrictions(night, min_stay=min_stay, reason="Event")

    for event in events:
        key = f"{event.property} {event.name} {event.start}"
        if key not in context.state:
            context.notify(f"{event.property}: minimum stay of {min_stay} nights for {event.name}")
            context.state[key] = True
