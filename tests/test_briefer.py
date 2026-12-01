from survival.engine.game import Game
from survival.engine.rules import Intent
from survival.pipeline.briefer import build_brief, render_brief
from survival.pipeline.retrieve import retrieve


def play(intent, inventory=None):
    game = Game(seed=1)
    game.state.food = game.state.water = 80
    game.state.temp = 50
    game.state.health = 100
    if inventory is not None:
        game.state.inventory = list(inventory)
    return game, game.play_turn(intent, "typed text")


def test_rejection_reason_is_player_safe():
    intent = Intent(description="stab myself", requires=["knife"])
    game, result = play(intent, inventory=["water bottle"])
    text = render_brief(build_brief(game, intent, result, "stab myself"))
    assert "no knife" in text
    assert "missing required" not in text


def test_unused_items_are_not_offered():
    intent = Intent(description="rest")
    game, result = play(intent, inventory=["water bottle", "blanket"])
    assert build_brief(game, intent, result)["items"] == []


def test_unchanged_needs_are_not_mentioned():
    intent = Intent(description="rest", minutes=5)
    game, result = play(intent)
    assert build_brief(game, intent, result)["notes"] == []


def test_retrieve_finds_tool_facts():
    assert any("cuts" in f for f in retrieve("sharpen the stick with the knife"))

from survival.pipeline.briefer import template_story


def test_stabilized_injury_gets_a_clear_reason():
    game = Game(seed=1)
    game.state.injuries = ["deep thigh cut"]
    game.state.injury_info = {"deep thigh cut": {"tier": "moderate", "effects": [],
                              "stabilize": {"by": ["bandage"], "hours": 48}, "phase": "stabilized", "since": 0}}
    game.state.inventory = ["bandage"]
    intent = Intent(description="bandage the cut", treats="deep thigh cut", treatment="bandage", requires=["bandage"])
    result = game.play_turn(intent, "bandage the cut")
    assert "already been treated" in build_brief(game, intent, result)["reason"]


def test_thirsty_player_is_told_about_the_bottle():
    game = Game(seed=1)
    game.state.inventory = ["water bottle"]
    game.state.water = 20
    intent = Intent(description="rest", minutes=5)
    result = game.play_turn(intent, "rest")
    brief = build_brief(game, intent, result)
    assert brief["hints"] and "water bottle" in brief["items"]


def test_template_story_reads_naturally():
    assert template_story({"outcome": "rejected", "reason": "the player has no knife", "action": "Stab"}) \
        == "You try, but you have no knife."
    assert template_story({"outcome": "success", "reason": "", "action": "Look for water"}) == "You look for water."
    assert template_story({"outcome": "failure", "reason": "", "action": "The player attempts a jump"}) \
        == "You try, and it goes badly."

def test_vague_success_template_mentions_time():
    brief = {"outcome": "success", "reason": "", "action": "I am alive tho", "elapsed_words": "several hours"}
    assert template_story(brief) == "Several hours pass."