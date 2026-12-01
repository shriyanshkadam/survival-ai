from survival.engine.rules import Intent
from survival.engine.state import GameState
from survival.engine.premise import apply_premise


def test_naming_a_tool_you_lack_adds_a_requirement():
    s = GameState(inventory=["matchbox"])
    i = Intent(description="light fire")
    apply_premise("use lighter to light fire", s, i)
    assert "lighter" in i.requires


def test_held_tool_is_not_required_again():
    s = GameState(inventory=["survival knife"])
    i = Intent(description="cut rope")
    apply_premise("use the knife to cut rope", s, i)
    assert i.requires == []


def test_stab_without_a_blade_requires_a_knife():
    s = GameState(inventory=["water bottle"])
    i = Intent(description="stab")
    apply_premise("stab myself", s, i)
    assert i.requires == ["knife"]