import tempfile
import unittest
from datetime import date
from pathlib import Path

from fake_context import FakeContext

import revbell
from revbell import script
from revbell.errors import InvalidParams
from revbell.tables import UhCat

# Installed with the package, where a customer finds them too.
_EXAMPLES = Path(revbell.__file__).parent / "examples"
_HEADER = '''"""A script."""

from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from revbell import Context
from revbell.params import GridTypeCode, UhTypeNandcCode
'''
_SETTINGS = '''

@dataclass(frozen=True)
class Params:
    order: list[UhTypeNandcCode]
    """From the cheapest to the most expensive."""

    grid_type: GridTypeCode | None = None
'''


def _context() -> FakeContext:
    uh_cats = [
        UhCat(
            property="P",
            uh_cat=code,
            name=code,
            uh_type=None,
            uh_type_nandc=code,
            is_reference=True,
            custom_fields={},
        )
        for code in ["STD", "SUP"]
    ]
    return FakeContext(date(2027, 1, 10), uh_cats=uh_cats)


class ParamsTest(unittest.TestCase):
    def _load(self, code: str) -> script.Script:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "script.py"
            path.write_text(_HEADER + code)
            return script.load(path)

    def test_a_script_describes_what_it_asks_for(self) -> None:
        described = script.describe(script.load(_EXAMPLES / "keep_order.py"))
        self.assertEqual(
            described["description"],
            "Correct Revbell's alerts: one uh_cat stays cheaper than another.",
        )
        self.assertEqual(
            described["params"],
            {
                "type": "object",
                "properties": {
                    "lower": {
                        "type": "string",
                        "x-revbell-code": "uh_cat",
                        "description": "The one that stays cheaper.",
                    },
                    "higher": {
                        "type": "string",
                        "x-revbell-code": "uh_cat",
                        "description": "The one that stays more expensive.",
                    },
                    "gap": {
                        "type": "number",
                        "description": "The smallest difference in price.",
                        "default": 1,
                    },
                },
                "required": ["lower", "higher"],
                "additionalProperties": False,
            },
        )

    def test_every_example_describes_itself(self) -> None:
        for path in sorted(_EXAMPLES.glob("*.py")):
            described = script.describe(script.load(path))
            self.assertTrue(described["description"], path.name)
            for name, setting in described["params"]["properties"].items():
                self.assertTrue(setting["description"], f"{path.name} {name}")

    def test_every_kind_of_setting(self) -> None:
        loaded = self._load('''

@dataclass(frozen=True)
class Params:
    order: list[UhTypeNandcCode]
    """Codes."""

    side: Literal["up", "down"]
    """A word."""

    since: date
    """A day."""

    share: float
    """A number."""

    grids: list[GridTypeCode] = field(default_factory=list)
    """Codes with a default."""


def handler(context: Context[Params]) -> None:
    pass
''')
        properties = script.describe(loaded)["params"]["properties"]
        self.assertEqual(
            properties["order"]["items"], {"type": "string", "x-revbell-code": "uh_type_nandc"}
        )
        self.assertEqual(properties["side"]["enum"], ["up", "down"])
        self.assertEqual(properties["since"]["format"], "date")
        self.assertEqual(properties["grids"]["default"], [])

        values = {"order": ["SUP"], "side": "up", "since": "2027-02-01", "share": 1}
        settings = script.read_params(loaded, values, _context())
        self.assertEqual(settings.since, date(2027, 2, 1))
        self.assertEqual(settings.share, 1.0)
        self.assertIsInstance(settings.share, float)

    def test_wrong_settings_are_all_named_before_the_run(self) -> None:
        loaded = script.load(_EXAMPLES / "block_raise.py")
        with self.assertRaises(InvalidParams) as raised:
            script.read_params(loaded, {"order": "STD", "gap": 1}, _context())
        self.assertEqual(
            raised.exception.problems,
            [
                "gap: not a setting of this script",
                "order: expected a list of uh_type_nandc codes, got 'STD'",
            ],
        )
        with self.assertRaises(InvalidParams) as raised:
            script.read_params(loaded, {"order": ["STD", "DLX"]}, _context())
        self.assertEqual(
            raised.exception.problems, ["order: 'DLX' is not one of your uh_type_nandc"]
        )
        with self.assertRaises(InvalidParams) as raised:
            script.read_params(loaded, {}, _context())
        self.assertEqual(
            raised.exception.problems, ["order: missing, expected a list of uh_type_nandc codes"]
        )

    def test_a_number_is_not_true_or_false(self) -> None:
        loaded = script.load(_EXAMPLES / "competitors.py")
        with self.assertRaises(InvalidParams):
            script.read_params(loaded, {"discount": True}, _context())

    def test_a_script_without_settings_takes_none(self) -> None:
        loaded = self._load("""

def handler(context: Context) -> None:
    pass
""")
        self.assertIsNone(script.read_params(loaded, {}, _context()))
        self.assertEqual(script.describe(loaded)["params"]["properties"], {})
        with self.assertRaises(InvalidParams):
            script.read_params(loaded, {"units": 10}, _context())

    def test_a_setting_without_text_is_refused_on_load(self) -> None:
        with self.assertRaisesRegex(TypeError, "grid_type: .* is not supported"):
            self._load(_SETTINGS + "\n\ndef handler(context: Context[Params]) -> None:\n    pass\n")
        with self.assertRaisesRegex(TypeError, "Params.order: say what to give"):
            self._load("""

@dataclass(frozen=True)
class Params:
    order: list[UhTypeNandcCode]


def handler(context: Context[Params]) -> None:
    pass
""")

    def test_a_script_says_what_it_does(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "script.py"
            path.write_text(
                _HEADER.replace('"""A script."""', "")
                + "\n\ndef handler(context: Context) -> None:\n    pass\n"
            )
            with self.assertRaisesRegex(ValueError, "Say what the script does"):
                script.load(path)


if __name__ == "__main__":
    unittest.main()
