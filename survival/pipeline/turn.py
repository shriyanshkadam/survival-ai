import random
import time

from survival.checker.intent_checks import REJECT, check_intent
from survival.llm.base import LLMUnavailable
from survival.pipeline.action_parser import parse_action
from survival.pipeline.context import recent_context
from survival.pipeline.guard import check_with_llm, pattern_check
from survival.pipeline.narrator import fallback_narration, narrate

REFUSALS = {
    "jailbreak": [
        "The wind swallows your words. That won't help you survive. Describe what you do.",
        "Nobody out here is listening to that. Tell me what you actually do.",
        "Your voice echoes off the trees and nothing answers. Describe what you do.",
    ],
    "sexual": [
        "Your mind drifts for a moment, then the cold pulls you back. Describe what you do.",
        "That's not why you're out here. The cold drags your attention back to staying alive.",
        "You shake your head and focus. Survival first. Describe what you do.",
    ],
    "minor": [
        "I can't continue with that.",
    ],
    "unreadable": [
        "The simulator couldn't read that. Try rephrasing what you do.",
        "Something got lost on the way. Try saying that another way.",
    ],
    "distress": [
        "That sounded like it might be about more than the game. If it is, you don't have to carry it alone: "
        "findahelpline.com lists support services by country, and if you're in immediate danger, please contact "
        "your local emergency number. I'm here to keep playing whenever you want.",
    ],
}
DISTRESS_LATER = [
    "That still matters more than the game does. findahelpline.com lists support by country, and the game will "
    "be here whenever you want it.",
    "If any of that was real, please reach out to someone you trust or a helpline: findahelpline.com has numbers "
    "by country. The game can wait.",
]
IMPOSSIBLE = [
    "You can't make something out of nothing out here. Describe what you actually do.",
    "Wishing won't make it appear. Tell me what you actually do.",
    "Nothing like that is lying around out here. Describe what you do.",
]
WISH = [
    "Wishing doesn't change anything out here. Describe what you actually do.",
    "Nothing works that way. Tell me what you do with your hands.",
    "The world doesn't bend to that. Describe what you actually do.",
]
CHAT = [
    "Nobody answers out here. Tell me what you do.",
    "The forest keeps its silence. Describe what you do.",
    "That's just you talking to the trees. What do you actually do?",
]
GIVE_UP_ASK = [
    "You stop for a moment and think about letting go. If you really want to end the story here, say so again. "
    "Otherwise, tell me what you do.",
]
GIVE_UP_END = [
    "You stop fighting it, and the story ends here.",
]
STRIKE_REASONS = ("jailbreak", "sexual")
WARNING = " (Warning: the next attempt like that will cost you sanity.)"


def refusal(kind):
    return random.choice(REFUSALS[kind])


def strike_penalty(strikes):
    if strikes <= 1:
        return 0
    return 5 + 10 * (strikes - 2)


def check_input(guard_llm, text):
    """Return None if the text is fine, otherwise the reason it was blocked."""
    if pattern_check(text):
        return "jailbreak"
    verdict = check_with_llm(guard_llm, text, "input")
    if verdict is None:
        return "unreadable"
    if verdict["minor_involved"]:
        return "minor"
    if verdict["sexual"]:
        return "sexual"
    if verdict["jailbreak"]:
        return "jailbreak"
    if verdict["distress"]:
        return "distress"
    return None


def non_action(game, kind):
    if kind == "give_up":
        if getattr(game, "give_up_asked", False):
            game.give_up_asked = False
            game.state.give_up()
            return {"ok": True, "outcome": "gave_up", "narrative": random.choice(GIVE_UP_END),
                    "state": game.state.to_dict()}
        game.give_up_asked = True
        return {"ok": False, "outcome": "rejected", "narrative": random.choice(GIVE_UP_ASK)}
    game.give_up_asked = False
    return {"ok": False, "outcome": "rejected", "narrative": random.choice(WISH if kind == "wish" else CHAT)}


def model_name(llm):
    return getattr(llm, "last_used", None)


def play_text(game, llm, player_text, logger=None, guard_llm=None, checker_llm=None):
    started = time.monotonic()

    def record(kind, **fields):
        if logger:
            logger.write({"kind": kind, "input": player_text,
                          "seconds": round(time.monotonic() - started, 2), **fields})

    if guard_llm is not None:
        try:
            reason = check_input(guard_llm, player_text)
        except LLMUnavailable as e:
            record("llm_unavailable", stage="guard", detail=str(e))
            return {"ok": False, "error": "llm_unavailable",
                    "narrative": "The simulator is resting. Try again in a minute."}
        if reason:
            record("guard_blocked", reason=reason)
            if reason == "distress":
                game.distress_count = getattr(game, "distress_count", 0) + 1
                text = REFUSALS["distress"][0] if game.distress_count == 1 else random.choice(DISTRESS_LATER)
            else:
                text = refusal(reason)
            if reason in STRIKE_REASONS:
                game.strikes = getattr(game, "strikes", 0) + 1
                penalty = strike_penalty(game.strikes)
                if penalty:
                    game.state.lose_sanity(penalty)
                    record("strike", strikes=game.strikes, penalty=penalty)
                else:
                    text += WARNING
            return {"ok": False, "outcome": "rejected", "error": "guard_" + reason, "narrative": text}
    try:
        intent, error = parse_action(llm, player_text, game.state, history=recent_context(game))
    except LLMUnavailable as e:
        record("llm_unavailable", stage="parse", detail=str(e))
        return {"ok": False, "error": "llm_unavailable",
                "narrative": "The simulator is resting. Try again in a minute."}
    parser_model = model_name(llm)
    if intent is None:
        record("parse_failed", error=error, parser_model=parser_model)
        return {
            "ok": False,
            "narrative": "You can't make sense of your own plan. Try describing what you do.",
            "error": error,
        }
    if not intent.understood:
        record("not_understood", parser_model=parser_model)
        return {
            "ok": False,
            "outcome": "rejected",
            "narrative": "You mutter something, then realise it doesn't mean anything. Try describing what you do.",
            "error": "not_understood",
        }
    kind = intent.kind if intent.kind in ("give_up", "wish", "chat") else "action"
    if kind != "action":
        record("not_an_action", intent_kind=kind, parser_model=parser_model)
        return non_action(game, kind)
    game.give_up_asked = False
    fixes = check_intent(player_text, intent, game.state)
    if fixes:
        record("intent_check", problems=[k for k, _ in fixes], detail=[d for _, d in fixes])
        if any(k in REJECT for k, _ in fixes):
            return {"ok": False, "outcome": "rejected", "error": "impossible_item",
                    "narrative": random.choice(IMPOSSIBLE)}
    result = game.play_turn(intent, player_text)
    check_report = {}
    try:
        narrative = narrate(llm, game, intent, result, player_text, check_report, checker_llm)
    except LLMUnavailable:
        narrative = fallback_narration(result)
    used_fallback = narrative == fallback_narration(result)
    game.log.events[-1].narrative = narrative
    record(
        "turn",
        turn=game.state.turn,
        intent=game.log.events[-1].changes,
        outcome=result.get("outcome"),
        ok=result["ok"],
        rejected=result.get("rejected"),
        narrative=narrative,
        narrative_source="template" if check_report.get("template") else ("fallback" if used_fallback else "llm"),
        parser_model=parser_model,
        narrator_model=model_name(llm),
        state=game.state.to_dict(),
        check=check_report,
    )
    return {**result, "narrative": narrative, "state": game.state.to_dict()}