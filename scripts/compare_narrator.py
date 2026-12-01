import copy
import sys

from dotenv import load_dotenv

load_dotenv()

from survival.engine.game import Game
from survival.engine.rules import Intent
from survival.llm.factory import build_llm
from survival.pipeline.narrator import build_messages_with_brief

SCENES = [
    ("sleep", dict(description="sleep until morning", minutes=360, effort="rest"), "sleep until morning",
     ["water bottle", "bear spray"]),
    ("wait", dict(description="wait quietly", minutes=60, effort="rest"), "wait", ["water bottle"]),
    ("look around", dict(description="look around", minutes=20), "look around", ["water bottle"]),
    ("drink", dict(description="drink from the water bottle", consumes=["water bottle"],
                   produces=["empty bottle"], new_item_sizes={"empty bottle": "small"}, ingests="water",
                   minutes=5), "drink from the water bottle", ["water bottle"]),
    ("climb fails", dict(description="scramble up the rocks", risk="certain", harm="moderate",
                         injury="bruised ribs", tags=["climb"], effort="heavy", stress="medium", minutes=20),
     "scramble up the rocks", ["water bottle"]),
    ("no knife", dict(description="stab myself", requires=["knife"]), "stab myself", ["water bottle"]),
    ("forage", dict(description="search for berries", ingests="berries", minutes=45), "search for berries",
     ["water bottle"]),
]
MODELS = sys.argv[1:] or ["groq-gpt-oss-20b", "nvidia-bolt", "groq-qwen"]


def play(fields, text, inventory):
    game = Game(seed=1)
    s = game.state
    s.inventory = list(inventory)
    s.capacity = 10
    s.injuries.clear()
    s.injury_info.clear()
    s.food = s.water = 80.0
    s.temp = 50.0
    s.health = 100
    intent = Intent(**copy.deepcopy(fields))
    result = game.play_turn(intent, text)
    return game, intent, result


for name, fields, text, inventory in SCENES:
    game, intent, result = play(fields, text, inventory)
    messages, _ = build_messages_with_brief(game, intent, result, text)
    print(f"\n=== {name}  ({result['outcome']}) ===")
    for model in MODELS:
        try:
            llm = build_llm([model])
            story = " ".join(llm.generate(messages, temperature=0.7, max_tokens=200).split())
        except Exception as e:
            story = f"(failed: {str(e)[:80]})"
        print(f"[{model}] {story}")