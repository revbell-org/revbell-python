"""How Revbell loads a rule, describes it and reads its settings. A rule does not need it."""

import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from revbell import on, params
from revbell.context import Context
from revbell.errors import InvalidParams

_TRIGGERS = {
    on.Night: "night",
    on.BookingsUpdated: "bookings_updated",
    on.Schedule: "schedule",
}

_NO_PARAMS = {"type": "object", "properties": {}, "required": [], "additionalProperties": False}


@dataclass(frozen=True)
class Rule:
    description: str
    handlers: list[on.Handler]
    params: type[params.Dataclass] | None
    params_schema: dict[str, Any]


def load(path: Path) -> Rule:
    """Imports the file, which runs the customer's code: only in the sandbox."""
    on.HANDLERS.clear()
    spec = importlib.util.spec_from_file_location("rule", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    # inspect finds the source of Params through it, to read the text under each field.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    if not on.HANDLERS:
        raise ValueError("The rule has no handler: put @on.night above a function")
    if not module.__doc__:
        raise ValueError('Say what the rule does, in a """text""" on the first line of the file')
    declared = {handler.params for handler in on.HANDLERS}
    if len(declared) > 1:
        raise TypeError("Every handler of a rule takes the same Context[Params]")
    settings = declared.pop()
    # Read now: the text under each field comes from the file, which may be gone later.
    schema = params.schema(settings) if settings else _NO_PARAMS
    return Rule(module.__doc__.strip(), list(on.HANDLERS), settings, schema)


def trigger_name(handler: on.Handler) -> str:
    return _TRIGGERS[type(handler.trigger)]


def describe(rule: Rule) -> dict[str, Any]:
    """What the app and the Revbell MCP show of a rule, without reading its code."""
    return {
        "description": rule.description,
        "triggers": [_trigger(handler.trigger) for handler in rule.handlers],
        "params": rule.params_schema,
    }


def _trigger(trigger: on.Trigger) -> dict[str, str]:
    if isinstance(trigger, on.Schedule):
        return {"on": "schedule", "at": trigger.at.strftime("%H:%M")}
    return {"on": _TRIGGERS[type(trigger)]}


def read_params(rule: Rule, values: dict[str, Any], context: Context[Any]) -> Any:
    """The settings to give the handler, once checked. Raises InvalidParams."""
    if rule.params:
        return params.parse(rule.params, values, context)
    if values:
        raise InvalidParams([f"{name}: not a setting of this rule" for name in values])
    return None
