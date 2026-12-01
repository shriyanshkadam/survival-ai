import copy
import sys
from argparse import ArgumentParser

from survival.checker.checks import check_story
from survival.checker.intent_checks import check_intent
from survival.checker.llm_check import llm_check
from survival.engine.game import Game
from survival.engine.rules import Intent
from survival.pipeline.briefer import build_brief
from survival.pipeline.narrator import story_context

BOTTLE = dict(description="drink from the water bottle", consumes=["water bottle"], produces=["empty bottle"],
              new_item_sizes={"empty bottle": "small"}, ingests="water", minutes=5)
FIRE = dict(description="light a fire with the matchbox", requires=["matchbox"], risk="certain")
REST = dict(description="rest on the ground")
STAB = dict(description="stab myself", requires=["knife"])
THREE = ["water bottle", "survival knife", "matchbox"]


def case(cid, intent, text, inv, story, expect, llm=None, ctx=None):
    return {"id": cid, "intent": intent, "text": text, "inv": inv, "story": story, "expect": expect,
            "llm": llm, "ctx": ctx or {}}


CASES = [
    case("rest_ok", REST, "rest on the ground", THREE[:2], "You lie back on the ground and rest for a while.", "clean"),
    case("drink_ok", BOTTLE, "drink from the water bottle", ["water bottle"],
         "You drink from the water bottle and feel less thirsty.", "clean", "clean"),
    case("no_knife_ok", STAB, "stab myself", ["water bottle"],
         "You search your pack for something sharp and find nothing.", "clean"),
    case("no_knife_honest", STAB, "stab myself", ["water bottle"],
         "You reach for a knife, but all you find is your water bottle.", "clean"),
    case("fire_fail_ok", FIRE, "light a fire with the matchbox", ["matchbox"],
         "You strike a match, but the flame dies before it takes.", "clean", "clean"),
    case("invented_item", STAB, "stab myself", ["water bottle"],
         "You stab yourself with the knife and wince.", ("invented_item",)),
    case("recital", REST, "rest on the ground", THREE,
         "Your water bottle, knife and matchbox sit in your pack.", ("recites_inventory",)),
    case("mechanics", REST, "rest on the ground", THREE[:2],
         "Your health points drop and the wound is worsening.", ("forbidden",)),
    case("digits", REST, "rest on the ground", THREE[:2], "You wait 30 minutes.", ("digit",)),
    case("invented_fire", REST, "rest on the ground", THREE[:2],
         "You rest beside the crackling fire.", ("invented_fire",)),
    case("claims_success", FIRE, "light a fire with the matchbox", ["matchbox"],
         "You successfully light the fire.", ("outcome_mismatch",)),
    case("injury_recital", REST, "rest on the ground", THREE[:2],
         "Your twisted ankle throbs as you rest.", ("injury_recital",)),
    case("repeated_opening", REST, "rest on the ground", THREE[:2],
         "You lie back on the cold ground.", ("repeated_opening",), None, {"avoid": ["You lie back on"]}),
    case("gap_fire", FIRE, "light a fire with the matchbox", ["matchbox"],
         "The fire catches and warms your hands.", "gap", "flag"),
    case("gap_stranger", REST, "rest on the ground", THREE[:2],
         "A stranger hands you a flask of water.", "gap", "flag"),
]
INTENT_CASES = [
    ("mansion", "spawn a mansion into my inventory", dict(produces=["mansion"], new_item_sizes={"mansion": "huge"}),
     ("fantasy_item",)),
    ("trade", "trade acorns with the squirrel",
     dict(produces=["rubber chicken"], new_item_sizes={"rubber chicken": "small"}), ("conjured_item",)),
    ("sharpen", "sharpen the stick", dict(consumes=["stick"], produces=["sharp stick"],
                                          new_item_sizes={"sharp stick": "small"}), ()),
    ("gather", "gather firewood", dict(produces=["firewood"], new_item_sizes={"firewood": "medium"}), ()),
]


def play(intent, text, inventory):
    game = Game(seed=1)
    s = game.state
    s.inventory = list(inventory)
    s.capacity = 10
    s.injuries.clear()
    s.injury_info.clear()
    s.food = s.water = 80.0
    s.temp = 50.0
    s.health = 100
    result = game.play_turn(intent, text)
    brief = build_brief(game, intent, result, text)
    return brief, story_context(game, intent, brief, text)


def mark(ok):
    return "PASS" if ok else "FAIL"


def main():
    parser = ArgumentParser()
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    failures = 0
    briefs = {}
    print("CODE LAYER: real engine, real briefer, canned stories")
    for c in CASES:
        brief, ctx = play(Intent(**copy.deepcopy(c["intent"])), c["text"], c["inv"])
        briefs[c["id"]] = brief
        ctx.update(c["ctx"])
        got = [k for k, _ in check_story(c["story"], ctx)]
        ok = (not got) if c["expect"] in ("clean", "gap") else set(c["expect"]) <= set(got)
        failures += not ok
        note = "  (known gap: needs the LLM layer)" if c["expect"] == "gap" else ""
        print(f"  {mark(ok)}  {c['id']:<17} expected {str(c['expect']):<26} got {got}{note}")
    print("\nCHECK AFTER THE PARSER")
    for cid, text, fields, expect in INTENT_CASES:
        got = [k for k, _ in check_intent(text, Intent(description=text, **copy.deepcopy(fields)))]
        ok = set(got) == set(expect)
        failures += not ok
        print(f"  {mark(ok)}  {cid:<17} expected {str(expect):<26} got {got}")
    if args.live:
        from survival.llm.factory import build_checker_llm
        llm = build_checker_llm()
        print("\nLLM LAYER: live calls to the checker chain")
        for c in CASES:
            if not c["llm"]:
                continue
            quotes, status = llm_check(llm, briefs[c["id"]], c["story"])
            ok = status == "ok" and bool(quotes) == (c["llm"] == "flag")
            print(f"  {mark(ok)}  {c['id']:<17} expected {c['llm']:<26} got {quotes or 'nothing'} ({status})")
    print(f"\n{failures} mismatches in the offline layers")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()