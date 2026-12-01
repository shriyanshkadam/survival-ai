from survival.checker.intent_checks import check_intent
from survival.engine.rules import Intent
from survival.engine.state import GameState


def kinds(text, **fields):
    return [k for k, _ in check_intent(text, Intent(description=text, **fields))]


def test_fantasy_item_is_flagged():
    assert "fantasy_item" in kinds("spawn a mansion into my inventory", produces=["mansion"],
                                   new_item_sizes={"mansion": "huge"})


def test_trade_with_nothing_is_conjured():
    assert "conjured_item" in kinds("trade acorns with the squirrel", produces=["rubber chicken"],
                                    new_item_sizes={"rubber chicken": "small"})


def test_crafting_and_gathering_are_fine():
    assert kinds("sharpen the stick", consumes=["stick"], produces=["sharp stick"],
                 new_item_sizes={"sharp stick": "small"}) == []
    assert kinds("gather firewood", produces=["firewood"], new_item_sizes={"firewood": "medium"}) == []


def test_too_many_items_are_trimmed():
    names = [f"stick{i}" for i in range(5)]
    intent = Intent(description="gather sticks", produces=names, new_item_sizes={n: "small" for n in names})
    assert ("too_many_items", "5") in check_intent("gather sticks", intent)
    assert len(intent.produces) == 3 and len(intent.new_item_sizes) == 3


def test_treats_name_is_matched_to_a_real_injury():
    state = GameState(injuries=["deep thigh cut"])
    intent = Intent(description="bandage", treats="deep thigh cut (stabilized)", treatment="bandage")
    assert ("treats_fixed", "deep thigh cut (stabilized) -> deep thigh cut") in check_intent("bandage the cut", intent, state)
    assert intent.treats == "deep thigh cut"