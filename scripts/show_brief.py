from survival.engine.game import Game
from survival.engine.rules import Intent
from survival.pipeline.briefer import build_brief, render_brief

game = Game(7)
game.state.inventory = ["water bottle"]
intent = Intent(description="stab myself", requires=["knife"])
result = game.play_turn(intent, "stab myself")
print(render_brief(build_brief(game, intent, result, "stab myself")))