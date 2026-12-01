from survival.checker.checks import check_story, fix_note, has_hard
from survival.checker.llm_check import llm_check, should_check
from survival.engine.clock import hour_at, phase_of_day
from survival.engine.needs import temp_word
from survival.engine.state import Phase
from survival.llm.base import LLMUnavailable
from survival.pipeline.briefer import build_brief, render_brief, template_story

STYLE = (
    "You narrate a realistic survival game, one short turn at a time. "
    "Voice: second person, present tense, plain words, calm and a little dry. Write one paragraph of 2 or 3 short "
    "sentences, concrete and physical, specific to this place, the time of day and the temperature. "
    "Begin with what the player does, then what follows, then, only if it matters, one detail from the setting. "
    "Vary how your sentences start. "
    "The facts are the whole truth: use only the items, injuries and events they list. Do not add people, animals, "
    "fires, shelters or objects. Weather, light, sounds and the ground underfoot are fine when they fit the "
    "setting, the time of day and the temperature. "
    "Show results through the body and the world (a dry throat, a trembling hand, a lengthening shadow) and never "
    "name numbers or stats. "
    "Waiting and sleeping take real time: say how the light and the player's body change. "
    "If the action did not work, show the attempt and the specific reason in the story, and never say it was "
    "refused. "
    "The player stays alive unless the facts say they have just died. "
    "Hard limits: no digits, no metaphors, no game terms, and never the words stabilized, acute, worsening or "
    "tier. "
    "Examples of the voice (never copy their wording):\n"
    "Facts: Action: sleep until morning. Time: it was dusk and is now night. Time passed: several hours. Cold. "
    "Player is getting thirsty.\n"
    "Story: You curl up on the ground and sleep in broken pieces while the cold seeps up from below. "
    "When you wake, the dusk has turned to full dark and your tongue sticks to the roof of your mouth.\n"
    "Facts: Action: stab myself. Result: it was not possible. Reason: the player has no knife.\n"
    "Story: You pat down your pockets and your pack for something sharp. Nothing in there has an edge, "
    "and your hands come away empty.\n"
    "Facts: Action: scramble up the rocks. Result: it went wrong. Player is much weaker.\n"
    "Story: You get both hands on the wet rock and haul yourself up until a hold crumbles under your foot. "
    "You slam into the slope, and the pain locks your breath for a long moment.\n"
    "Facts: Action: drink from the water bottle. Less thirsty. Items: water bottle, empty bottle.\n"
    "Story: You tip the bottle back and drink slowly, making each swallow count. "
    "The thirst loosens a little, and the bottle weighs nothing in your hand when you lower it.\n"
)

SANITY_NOTES = {
    "steady": "",
    "frayed": "The player is rattled: let one small perception feel slightly off, like a sound that stops too suddenly.",
    "unraveling": "The player is close to breaking: use short, fragmented sentences and let one thing they perceive "
                  "be unreliable.",
}

HEALTH_BANDS = [(75, "fine"), (50, "hurt"), (25, "badly hurt"), (0, "near death")]
SANITY_BANDS = [(60, "steady"), (30, "frayed"), (0, "unraveling")]
NEED_BANDS = [(60, "fine"), (30, "low"), (10, "very low"), (0, "empty")]


def band(value, bands):
    for minimum, label in bands:
        if value >= minimum:
            return label
    return bands[-1][1]


def tidy(text):
    return " ".join((text or "").split())


def fallback_narration(result):
    if result["outcome"] == "rejected":
        return "You hesitate. That is not something you can do right now."
    if result["outcome"] == "failure":
        return "It goes wrong, and you pay for it."
    return "It works, for now."


def build_messages_with_brief(game, intent, result, player_text):
    s = game.state
    mind = band(s.sanity, SANITY_BANDS)
    in_trouble = band(s.health, HEALTH_BANDS) in ("badly hurt", "near death") or mind == "unraveling"
    brief = build_brief(game, intent, result, player_text)
    facts = render_brief(brief)
    if s.phase == Phase.DEAD:
        facts += "\nThe player has just died: write their last moments quietly, in the present tense."
    system = (STYLE + (" No jokes now: the player is in real trouble." if in_trouble else "")
              + " " + SANITY_NOTES[mind]).strip()
    return [{"role": "system", "content": system}, {"role": "user", "content": facts}], brief


def build_messages(game, intent, result, player_text):
    return build_messages_with_brief(game, intent, result, player_text)[0]


def story_context(game, intent, brief, player_text):
    event = game.log.events[-1]
    held = set(event.state_before["inventory"]) | set(event.state_after["inventory"])
    return {
        "held": sorted(held), "allowed": brief["items"],
        "typed": f"{player_text or ''} {intent.description}",
        "recent_inputs": " ".join(e.player_input or "" for e in game.log.events[-4:-1]),
        "outcome": brief["outcome"], "daytime": brief["daytime"], "temp": brief["temp"],
        "changes": brief["changes"], "avoid": brief["avoid"],
        "recent": [e.narrative for e in game.log.events[-7:-1] if e.narrative],
        "dead": game.state.phase == Phase.DEAD,
    }


def narrate(llm, game, intent, result, player_text, report=None, checker_llm=None):
    report = report if report is not None else {}
    messages, brief = build_messages_with_brief(game, intent, result, player_text)
    text = tidy(llm.generate(messages, temperature=0.7, max_tokens=200))
    if not text:
        return fallback_narration(result)
    ctx = story_context(game, intent, brief, player_text)
    problems = check_story(text, ctx)
    report.update({"problems": [k for k, _ in problems], "regenerated": False, "template": False})
    asked_llm = False
    if checker_llm is not None and not has_hard(problems) and should_check(brief["outcome"]):
        quotes, status = llm_check(checker_llm, brief, text)
        report["llm"] = status
        asked_llm = bool(quotes)
        problems += [("unsupported_claim", q) for q in quotes]
        report["problems"] = [k for k, _ in problems]
    if problems:
        report["details"] = [[k, str(d)[:100]] for k, d in problems]
        report["first_draft"] = text[:300]
    if not problems:
        return text
    retry = ""
    try:
        retry = tidy(llm.generate(messages + [{"role": "assistant", "content": text},
                                              {"role": "user", "content": fix_note(problems)}],
                                  temperature=0.7, max_tokens=200))
    except LLMUnavailable:
        pass
    report["regenerated"] = True
    if retry:
        again = check_story(retry, ctx)
        if asked_llm and not has_hard(again):
            again += [("unsupported_claim", q) for q in llm_check(checker_llm, brief, retry)[0]]
        report["after"] = [k for k, _ in again]
        if not has_hard(again):
            return retry
    if not has_hard(problems):
        return text
    report["template"] = True
    return template_story(brief)


OPENING_STYLE = (
    "You open a realistic survival game. Write one short paragraph of 3 or 4 sentences in second person, present "
    "tense, in plain words. Say who the player is, where they are and how they got here; how they are hurt (name "
    "each injury once); what they carry (names only, never what they are for); and the time of day. "
    "State each fact once and never repeat an idea in different words. Mention hunger, thirst or temperature only "
    "if the facts list them under Needs that matter. "
    "Use ONLY the facts given and never invent items, injuries, objects or places. "
    "No metaphors, no jokes, no digits, no game terms. "
)


def opening_needs(s):
    parts = []
    if band(s.food, NEED_BANDS) != "fine":
        parts.append(f"hunger {band(s.food, NEED_BANDS)}")
    if band(s.water, NEED_BANDS) != "fine":
        parts.append(f"thirst {band(s.water, NEED_BANDS)}")
    word = temp_word(s.temp)
    if word != "comfortable":
        parts.append(f"temperature {word}")
    return f"Needs that matter: {'; '.join(parts)}.\n" if parts else ""


def build_opening_messages(game):
    s = game.state
    sc = game.scenario
    mind = band(s.sanity, SANITY_BANDS)
    condition = band(s.health, HEALTH_BANDS)
    daytime = phase_of_day(hour_at(sc.start_hour, s.elapsed_minutes))
    facts = (
        f"Player: {sc.character}.\n"
        f"Setting: {sc.setting}.\n"
        f"How they got here: {sc.cause}.\n"
        f"Time of day: {daytime}.\n"
        f"Injuries: {', '.join(s.injuries) or 'none'}.\n"
        f"Carrying: {', '.join(s.inventory) or 'nothing'}.\n"
        f"Hours since things went wrong: {sc.hours_out}.\n"
    ) + opening_needs(s)
    if condition != "fine":
        facts += f"Condition: {condition}.\n"
    if mind != "steady":
        facts += f"Mental state: {mind}.\n"
    system = (OPENING_STYLE + " " + SANITY_NOTES[mind]).strip()
    return [{"role": "system", "content": system}, {"role": "user", "content": facts}]


def fallback_opening(game):
    sc = game.scenario
    s = game.state
    return (
        f"You are a {sc.character}, {sc.setting}. You got here after: {sc.cause}. "
        f"Injuries: {', '.join(s.injuries) or 'none'}. You carry: {', '.join(s.inventory)}. "
        "Work out your next move."
    )


def narrate_opening(llm, game):
    try:
        text = tidy(llm.generate(build_opening_messages(game), temperature=0.6, max_tokens=300))
    except LLMUnavailable:
        return fallback_opening(game)
    return text or fallback_opening(game)