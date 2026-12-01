from survival.engine.game import Game
from survival.engine.rescue import RescuePlan
from survival.engine.rules import Intent
from survival.engine.state import Phase


class Fixed:
    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


def plan(**over):
    p = RescuePlan("dense forest", "plane crash", 1)
    p.window_days = 3
    p.day_chance = 0.5
    for k, v in over.items():
        setattr(p, k, v)
    return p


def test_plan_is_deterministic():
    a, b = RescuePlan("remote island", "plane crash", 5), RescuePlan("remote island", "plane crash", 5)
    assert (a.window_days, a.day_chance) == (b.window_days, b.day_chance)


def test_chance_is_capped_and_split_across_days():
    p = RescuePlan("desert highway", "plane crash", 1)
    assert p.total_chance <= 0.95
    assert abs(1 - (1 - p.day_chance) ** p.window_days - p.total_chance) < 1e-9


def test_nothing_happens_in_the_first_day():
    assert plan(rng=Fixed(0.0)).advance(1000) is None


def test_search_is_called_off_after_the_window():
    assert plan(rng=Fixed(0.99)).advance(3 * 1440 + 1) == "called_off"


def test_a_lucky_roll_rescues():
    assert plan(rng=Fixed(0.0)).advance(1440) == "rescued"


def test_a_signal_raises_the_chance_for_one_roll():
    quiet, signaled = plan(rng=Fixed(0.6)), plan(rng=Fixed(0.6))
    signaled.note_action("light a signal fire to attract help", "success")
    assert quiet.advance(1440) is None
    assert signaled.advance(1440) == "rescued"


def test_game_ends_when_rescued():
    game = Game(seed=1)
    game.rescue = plan(rng=Fixed(0.0))
    game.state.elapsed_minutes = 1439
    game.play_turn(Intent(description="wait", minutes=5), "wait")
    assert game.state.phase == Phase.ESCAPED
    assert game.play_turn(Intent(description="wait"), "wait")["ok"] is False


def test_game_ends_when_the_search_is_called_off():
    game = Game(seed=1)
    game.rescue = plan(rng=Fixed(0.99))
    game.state.elapsed_minutes = 3 * 1440 - 1
    game.play_turn(Intent(description="wait", minutes=5), "wait")
    assert game.state.phase == Phase.CALLED_OFF