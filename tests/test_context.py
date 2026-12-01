from survival.engine.game import Game
from survival.engine.rules import Intent
from survival.pipeline.context import recent_context


def test_empty_game_has_no_context():
    assert recent_context(Game(seed=1)) == "- (nothing yet)"


def test_context_keeps_only_the_last_turns():
    game = Game(seed=1)
    for i in range(5):
        game.play_turn(Intent(description="rest"), f"rest {i}")
    text = recent_context(game, count=3)
    assert "rest 4" in text and "rest 2" in text
    assert "rest 1" not in text


def test_story_is_included_only_when_asked():
    game = Game(seed=1)
    game.play_turn(Intent(description="rest"), "rest")
    game.log.events[-1].narrative = "Wind howls."
    assert "Wind howls." not in recent_context(game)
    assert "Wind howls." in recent_context(game, with_story=True)