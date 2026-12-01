from survival.checker.llm_check import llm_check, should_check
from survival.engine.game import Game
from survival.engine.rules import Intent
from survival.llm.base import LLMUnavailable
from survival.llm.mock import MockLLM
from survival.pipeline.narrator import narrate

BRIEF = {"action": "cut a rope", "outcome": "rejected", "reason": "the player has no knife", "changes": [],
         "items": [], "daytime": "day", "temp": "comfortable", "notes": []}
STORY = "You cut the rope with your knife and tie it around the branch."


class Down:
    def generate(self, *args, **kwargs):
        raise LLMUnavailable("down")


class Rng:
    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


def test_verified_quote_is_returned():
    llm = MockLLM(['{"unsupported": ["You cut the rope with your knife"]}'])
    assert llm_check(llm, BRIEF, STORY) == (["You cut the rope with your knife"], "ok")


def test_invented_quote_is_dropped():
    llm = MockLLM(['{"unsupported": ["A wolf howls in the distance"]}'])
    assert llm_check(llm, BRIEF, STORY) == ([], "ok")


def test_unreadable_and_down_do_not_block():
    assert llm_check(MockLLM(["nope"]), BRIEF, STORY) == ([], "unreadable")
    assert llm_check(Down(), BRIEF, STORY) == ([], "skipped")


def test_when_the_llm_layer_runs():
    assert should_check("failure", Rng(0.9)) and should_check("rejected", Rng(0.9))
    assert not should_check("success", Rng(0.9))
    assert should_check("success", Rng(0.1))


def test_llm_objection_causes_one_rewrite():
    game = Game(seed=1)
    intent = Intent(description="light a fire", risk="certain")
    result = game.play_turn(intent, "light a fire")
    narrator = MockLLM(["The fire catches and warms your hands.", "You try to light it, but the flame dies."])
    checker = MockLLM(['{"unsupported": ["The fire catches and warms your hands."]}', '{"unsupported": []}'])
    text = narrate(narrator, game, intent, result, "light a fire", {}, checker)
    assert text == "You try to light it, but the flame dies."
    assert len(narrator.calls) == 2 and len(checker.calls) == 2

def test_world_facts_reach_the_checker_prompt():
    llm = MockLLM(['{"unsupported": []}'])
    llm_check(llm, BRIEF, STORY, ["A deep thigh cut settles with bandage or pressure."])
    assert "settles with bandage" in llm.calls[0]["messages"][1]["content"]

