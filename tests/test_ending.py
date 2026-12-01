from survival.engine.game import Game
from survival.engine.state import Phase
from survival.llm.mock import MockLLM
from survival.pipeline.ending import FALLBACK, narrate_ending, why_lines


def finished(result, phase):
    game = Game(seed=2)
    game.rescue.result = result
    game.rescue.found_day = 2 if result == "rescued" else None
    game.state.phase = phase
    return game


def test_rescued_ending_uses_the_llm():
    game = finished("rescued", Phase.ESCAPED)
    assert narrate_ending(MockLLM(["A search team finds you at dawn."]), game) == "A search team finds you at dawn."


def test_empty_reply_uses_the_fallback():
    game = finished("called_off", Phase.CALLED_OFF)
    assert narrate_ending(MockLLM(["   "]), game) == FALLBACK["called_off"]


def test_no_closing_story_for_a_death():
    assert narrate_ending(MockLLM([]), finished(None, Phase.DEAD)) is None


def test_why_lines_explain_the_odds():
    text = " ".join(why_lines(finished("rescued", Phase.ESCAPED)))
    assert "%" in text and "day" in text