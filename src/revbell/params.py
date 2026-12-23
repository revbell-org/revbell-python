"""The settings of a rule: what it asks for, so that the same code works for every customer.

Declare them in a dataclass, and give it to the context of the handler:

    @dataclass(frozen=True)
    class Params:
        order: list[UhTypeNandcCode]
        \"\"\"From the cheapest to the most expensive.\"\"\"

        gap: float = 1
        \"\"\"The smallest difference in price.\"\"\"


    @on.night
    def handler(context: Context[Params]) -> None:
        for uh_type_nandc in context.params.order:
            ...

- The text under a field says what to give: the app shows it, and so does the Revbell MCP.
- A field without a default must be given.
- The values are checked before the handler runs: a missing one, a wrong type or a code you do
  not have stops the run with a message that names the field.
- A field is a `str`, `int`, `float`, `bool`, `date`, one of the codes below, a `Literal` of a
  few words, or a list of one of them.
"""

import ast
import inspect
import textwrap
from collections.abc import Callable, Mapping
from dataclasses import MISSING, Field, fields, is_dataclass
from datetime import date
from itertools import pairwise
from typing import (
    Any,
    ClassVar,
    Literal,
    NewType,
    Protocol,
    TypeAliasType,
    get_args,
    get_origin,
    get_type_hints,
)

from revbell.context import Context
from revbell.errors import InvalidParams

PropertyCode = NewType("PropertyCode", str)
UhCatCode = NewType("UhCatCode", str)
UhTypeCode = NewType("UhTypeCode", str)
UhTypeNandcCode = NewType("UhTypeNandcCode", str)
GridTypeCode = NewType("GridTypeCode", str)
YieldClassCode = NewType("YieldClassCode", str)


class Dataclass(Protocol):
    __dataclass_fields__: ClassVar[dict[str, Any]]


_CODES: dict[Any, str] = {
    PropertyCode: "property",
    UhCatCode: "uh_cat",
    UhTypeCode: "uh_type",
    UhTypeNandcCode: "uh_type_nandc",
    GridTypeCode: "grid_type",
    YieldClassCode: "yield_class",
}
_KNOWN_CODES: dict[str, Callable[[Context[Any]], set[str]]] = {
    "property": lambda c: {p.property for p in c.properties()},
    "uh_cat": lambda c: {u.uh_cat for u in c.uh_cats()},
    "uh_type": lambda c: {u.uh_type for u in c.uh_cats() if u.uh_type},
    "uh_type_nandc": lambda c: {u.uh_type_nandc for u in c.uh_cats() if u.uh_type_nandc},
    "grid_type": lambda c: {g.grid_type for g in c.grid_types()},
    "yield_class": lambda c: {y.yield_class for y in c.yield_classes()},
}
_SCALARS: dict[Any, dict[str, str]] = {
    str: {"type": "string"},
    int: {"type": "integer"},
    float: {"type": "number"},
    bool: {"type": "boolean"},
    date: {"type": "string", "format": "date"},
}


def params_class(function: Callable[..., None]) -> type[Dataclass] | None:
    """The dataclass of `Context[Params]` in the handler's signature, None for a bare `Context`."""
    hint = get_type_hints(function).get("context")
    if get_origin(hint) is not Context:
        return None
    (cls,) = get_args(hint)
    if not (isinstance(cls, type) and is_dataclass(cls)):
        raise TypeError(f"Context[{cls}]: give it a dataclass, like Context[Params]")
    docs = _field_docs(cls)
    for name, kind in get_type_hints(cls).items():
        if not _is_supported(kind):
            raise TypeError(
                f"{cls.__name__}.{name}: {kind} is not supported. Use str, int, float, bool, date,"
                " a code from revbell.params, a Literal, or a list of one of them"
            )
        if name not in docs:
            raise TypeError(f'{cls.__name__}.{name}: say what to give, in a """text""" under it')
    return cls


def schema(cls: type[Dataclass]) -> dict[str, Any]:
    """The JSON Schema of the settings, which the app and the Revbell MCP read."""
    hints, docs = get_type_hints(cls), _field_docs(cls)
    properties = {}
    for f in fields(cls):
        properties[f.name] = {**_json_type(hints[f.name]), "description": docs[f.name]}
        if _has_default(f):
            properties[f.name]["default"] = _to_json(_default(f))
    return {
        "type": "object",
        "properties": properties,
        "required": [f.name for f in fields(cls) if not _has_default(f)],
        "additionalProperties": False,
    }


def parse[P: Dataclass](cls: type[P], values: Mapping[str, Any], context: Context[Any]) -> P:
    """The settings set in the app, checked against the dataclass. Raises InvalidParams."""
    hints = get_type_hints(cls)
    problems = [f"{name}: not a setting of this rule" for name in values if name not in hints]
    given = {}
    for f in fields(cls):
        if f.name in values:
            value, problem = _convert(hints[f.name], values[f.name])
            if problem:
                problems.append(f"{f.name}: expected {problem}, got {values[f.name]!r}")
            else:
                given[f.name] = value
        elif not _has_default(f):
            problems.append(f"{f.name}: missing, expected {_say(hints[f.name])}")

    known: dict[str, set[str]] = {}
    for name, value in given.items():
        kind = _code_of(hints[name])
        if kind:
            if kind not in known:
                known[kind] = _KNOWN_CODES[kind](context)
            unknown = [
                c for c in (value if isinstance(value, list) else [value]) if c not in known[kind]
            ]
            problems += [f"{name}: {code!r} is not one of your {kind}" for code in unknown]

    if problems:
        raise InvalidParams(problems)
    return cls(**given)


# Python keeps no trace of the text under a field: it is read in the source.
def _field_docs(cls: type[Dataclass]) -> dict[str, str]:
    try:
        source = textwrap.dedent(inspect.getsource(cls))
    except (OSError, TypeError):
        return {}
    (node,) = ast.parse(source).body
    assert isinstance(node, ast.ClassDef)
    return {
        field.target.id: inspect.cleandoc(text.value.value)
        for field, text in pairwise(node.body)
        if isinstance(field, ast.AnnAssign)
        and isinstance(field.target, ast.Name)
        and isinstance(text, ast.Expr)
        and isinstance(text.value, ast.Constant)
        and isinstance(text.value.value, str)
    }


def _unalias(kind: Any) -> Any:
    return kind.__value__ if isinstance(kind, TypeAliasType) else kind


def _is_supported(kind: Any) -> bool:
    kind = _unalias(kind)
    if get_origin(kind) is list:
        (item,) = get_args(kind)
        return get_origin(_unalias(item)) is not list and _is_supported(item)
    if get_origin(kind) is Literal:
        return all(isinstance(word, str) for word in get_args(kind))
    return kind in _SCALARS or kind in _CODES


def _code_of(kind: Any) -> str | None:
    kind = _unalias(kind)
    if get_origin(kind) is list:
        return _code_of(get_args(kind)[0])
    return _CODES.get(kind)


def _json_type(kind: Any) -> dict[str, Any]:
    kind = _unalias(kind)
    if get_origin(kind) is list:
        return {"type": "array", "items": _json_type(get_args(kind)[0])}
    if get_origin(kind) is Literal:
        return {"type": "string", "enum": list(get_args(kind))}
    if kind in _CODES:
        return {"type": "string", "x-revbell-code": _CODES[kind]}
    return dict(_SCALARS[kind])


def _say(kind: Any, *, many: bool = False) -> str:
    kind = _unalias(kind)
    if get_origin(kind) is list:
        return "a list of " + _say(get_args(kind)[0], many=True)
    if get_origin(kind) is Literal:
        return ("each one of " if many else "one of ") + ", ".join(map(repr, get_args(kind)))
    if kind in _CODES:
        return f"{_CODES[kind]} codes" if many else f"a {_CODES[kind]} code"
    one, several = {
        str: ("a text", "texts"),
        int: ("a whole number", "whole numbers"),
        float: ("a number", "numbers"),
        bool: ("true or false", "true or false"),
        date: ("a date (YYYY-MM-DD)", "dates (YYYY-MM-DD)"),
    }[kind]
    return several if many else one


# (value, None) when it fits, (None, what was expected) otherwise.
def _convert(kind: Any, value: Any) -> tuple[Any, str | None]:
    unaliased = _unalias(kind)
    if get_origin(unaliased) is list:
        if not isinstance(value, list):
            return None, _say(kind)
        items = [_convert(get_args(unaliased)[0], item) for item in value]
        if any(problem for _, problem in items):
            return None, _say(kind)
        return [item for item, _ in items], None
    if get_origin(unaliased) is Literal:
        return (value, None) if value in get_args(unaliased) else (None, _say(kind))
    if unaliased is bool:
        return (value, None) if isinstance(value, bool) else (None, _say(kind))
    if unaliased is int:
        fits = isinstance(value, int) and not isinstance(value, bool)
        return (value, None) if fits else (None, _say(kind))
    if unaliased is float:
        fits = isinstance(value, int | float) and not isinstance(value, bool)
        return (float(value), None) if fits else (None, _say(kind))
    if unaliased is date:
        try:
            return date.fromisoformat(value), None
        except (TypeError, ValueError):
            return None, _say(kind)
    return (value, None) if isinstance(value, str) and value else (None, _say(kind))


def _has_default(f: Field[Any]) -> bool:
    return f.default is not MISSING or f.default_factory is not MISSING


def _default(f: Field[Any]) -> Any:
    return f.default_factory() if f.default_factory is not MISSING else f.default


def _to_json(value: Any) -> Any:
    if isinstance(value, list):
        return [_to_json(item) for item in value]
    return value.isoformat() if isinstance(value, date) else value
