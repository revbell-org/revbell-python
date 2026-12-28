"""How Revbell loads a script, describes it and reads its settings. A script does not need it.

A script is a file: a text on its first line that says what it does, and a function named
`handler` that takes the context. When it runs, on which properties and after which steps is
set in the automation, in the app: the same script works in any automation.
"""

import importlib.util
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from revbell import params
from revbell.context import Context
from revbell.errors import InvalidParams

_NO_PARAMS = {"type": "object", "properties": {}, "required": [], "additionalProperties": False}

type Handler = Callable[[Context[Any]], None]


@dataclass(frozen=True)
class Script:
    description: str
    handler: Handler
    params: type[params.Dataclass] | None
    params_schema: dict[str, Any]


def load(path: Path) -> Script:
    """Imports the file, which runs the customer's code: only in the sandbox."""
    spec = importlib.util.spec_from_file_location("script", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    # inspect finds the source of Params through it, to read the text under each field.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    handler: Handler | None = getattr(module, "handler", None)
    if not callable(handler):
        raise TypeError("The script has no handler: write def handler(context: Context) -> None")
    if not module.__doc__:
        raise ValueError('Say what the script does, in a """text""" on the first line of the file')
    settings = params.params_class(handler)
    # Read now: the text under each field comes from the file, which may be gone later.
    schema = params.schema(settings) if settings else _NO_PARAMS
    return Script(module.__doc__.strip(), handler, settings, schema)


def describe(script: Script) -> dict[str, Any]:
    """What the app and the Revbell MCP show of a script, without reading its code."""
    return {"description": script.description, "params": script.params_schema}


def read_params(script: Script, values: dict[str, Any], context: Context[Any]) -> Any:
    """The settings to give the handler, once checked. Raises InvalidParams."""
    if script.params:
        return params.parse(script.params, values, context)
    if values:
        raise InvalidParams([f"{name}: not a setting of this script" for name in values])
    return None
