import re
from collections import Counter

from survival.engine.clock import hour_at, phase_of_day
from survival.engine.needs import temp_word
from survival.pipeline.retrieve import retrieve

NEED_BANDS = [(60, "fine"), (30, "low"), (10, "very low"), (0, "empty")]
HEALTH_BANDS = [(75, "fine"), (50, "hurt"), (25, "badly hurt"), (0, "near death")]
HUNGER = {"fine": "", "low": "getting hungry", "very low": "very hungry", "empty": "starving"}
THIRST = {"fine": "", "low": "getting thirsty", "very low": "very thirsty", "empty": "desperately thirsty"}
TEMP_PHRASE = {"freezing": "freezing cold", "cold": "cold", "comfortable": "", "hot": "hot",
               "overheating": "dangerously hot"}
RESULT_WORDS = {"success": "it worked", "failure": "it went wrong", "rejected": "it was not possible"}
TIME_PASSES = {
    "a few minutes": "A few minutes pass.",
    "about half an hour": "About half an hour passes.",
    "about an hour": "About an hour passes.",
    "a couple of hours": "A couple of hours pass.",
    "several hours": "Several hours pass.",
    "many hours": "Many hours pass.",
}
GENERIC_FAILURE = "You try, and it goes badly."

SAFE_REASONS = (
    (re.compile(r"missing required item '([^']+)'"), lambda m: f"the player has no {m.group(1)}"),
    (re.compile(r"no '([^']+)' can be found here"), lambda m: f"there is no {m.group(1)} to be found here"),
    (re.compile(r"'([^']+)' is not something that can be eaten"),
     lambda m: f"{m.group(1)} is not something the player can eat or drink here"),
    (re.compile(r"you do not have an injury"), lambda m: "the player has no such injury to treat"),
    (re.compile(r"not enough space"), lambda m: "the pack has no room for that"),
    (re.compile(r"cannot happen from this action"), lambda m: "that could not realistically happen"),
)


def band(value, bands):
    for minimum, label in bands:
        if value >= minimum:
            return label
    return bands[-1][1]


def safe_reason(rejected, injury_info=None):
    for text in rejected or []:
        m = re.search(r"'([^']+)' cannot treat '([^']+)'", text)
        if m:
            info = (injury_info or {}).get(m.group(2), {})
            if info.get("phase") == "stabilized":
                return f"the {m.group(2)} has already been treated and is no longer getting worse"
            return f"that would not help the {m.group(2)} right now"
        for pattern, make in SAFE_REASONS:
            m = pattern.search(text)
            if m:
                return make(m)
    return "the player cannot do that right now"


def inventory_diff(before, after):
    b, a = Counter(before), Counter(after)
    return sorted((a - b).elements()), sorted((b - a).elements())


def need_notes(before, after):
    notes = []
    for key, words in (("food", HUNGER), ("water", THIRST)):
        was, now = band(before[key], NEED_BANDS), band(after[key], NEED_BANDS)
        if now != was and words[now]:
            notes.append(words[now])
    was, now = temp_word(before["temp"]), temp_word(after["temp"])
    if now != was and TEMP_PHRASE[now]:
        notes.append(TEMP_PHRASE[now])
    worse = band(after["health"], HEALTH_BANDS) != band(before["health"], HEALTH_BANDS)
    if worse and after["health"] < before["health"]:
        notes.append("feeling much weaker")
    return notes


def ingest_changes(effects):
    out = []
    if effects.get("food", 0) > 0:
        out.append("less hungry")
    if effects.get("water", 0) > 0:
        out.append("less thirsty")
    if effects.get("temp", 0) < 0:
        out.append("noticeably colder")
    if effects.get("sanity", 0) < 0:
        out.append("shaken")
    if effects.get("health", 0) < 0:
        out.append("feeling sick")
    if effects.get("injury"):
        out.append("hurt: " + effects["injury"][0])
    return out


def duration_words(minutes):
    if minutes < 10:
        return "a few minutes"
    if minutes < 40:
        return "about half an hour"
    if minutes < 90:
        return "about an hour"
    if minutes < 180:
        return "a couple of hours"
    if minutes < 420:
        return "several hours"
    return "many hours"


def build_brief(game, intent, result, player_text=""):
    # The typed text is deliberately not used: the narrator describes what happened, not what was typed.
    event = game.log.events[-1]
    before, after = event.state_before, event.state_after
    sc = game.scenario
    outcome = result["outcome"]
    added, removed = inventory_diff(before["inventory"], after["inventory"])
    changes = []
    if removed:
        changes.append("used up or lost: " + ", ".join(removed))
    if added:
        changes.append("now has: " + ", ".join(added))
    if result.get("ingested"):
        changes += ingest_changes(result["ingested"]["effects"])
    if result.get("found_nothing"):
        changes.append("searched and found nothing to eat or drink")
    if result.get("new_injury"):
        changes.append("injured: " + result["new_injury"])
    if result.get("hit_again"):
        changes.append("hit the already injured " + result["hit_again"] + " again")
    if result.get("treated"):
        changes.append("treated: " + result["treated"] + " (it is no longer getting worse)")
    items = sorted(set(added) | set(removed) | {r for r in intent.requires if r in after["inventory"]})
    hints = []
    held = after["inventory"]
    if after["water"] < 40 and any("bottle" in i and "empty" not in i for i in held):
        hints.append("The player is thirsty and carries a water bottle they could drink from.")
        items = sorted(set(items) | {i for i in held if "bottle" in i and "empty" not in i})
    if after["food"] < 40 and any("energy bar" in i or "ration" in i for i in held):
        hints.append("The player is hungry and carries food they could eat.")
        items = sorted(set(items) | {i for i in held if "energy bar" in i or "ration" in i})
    reason = safe_reason(result.get("rejected"), after["injury_info"]) if outcome == "rejected" else ""
    action = (intent.description or "act").strip().rstrip(".")
    minutes = after["elapsed_minutes"] - before["elapsed_minutes"]
    if outcome == "rejected":
        lead = ("the attempt and why it cannot work: " + reason
                + ". Do not describe any other part of the plan.")
    elif outcome == "failure":
        lead = "the attempt and how it goes wrong."
    elif intent.effort == "rest" or minutes >= 60:
        lead = "how the time passes and what changes in the light, the ground and the player's body."
    else:
        lead = "what the player does and what follows."
    words = " ".join([intent.description, intent.ingests, intent.treats, intent.treatment, intent.injury] + items)
    avoid = []
    for e in game.log.events[-4:-1]:
        first = (e.narrative or "").split()[:5]
        if first:
            avoid.append(" ".join(first))
    relevant = [i for i in after["injuries"]
                if i in (result.get("new_injury"), result.get("hit_again"), result.get("treated"))
                or any(w in words.lower() for w in i.lower().split() if len(w) > 3)]
    return {
        "scenario": f"{sc.character}, {sc.setting}, {sc.cause}",
        "daytime": phase_of_day(hour_at(sc.start_hour, after["elapsed_minutes"])),
        "daytime_before": phase_of_day(hour_at(sc.start_hour, before["elapsed_minutes"])),
        "elapsed_words": duration_words(minutes),
        "temp": temp_word(game.state.temp),
        "recent": [e.narrative for e in game.log.events[-4:-1] if e.narrative],
        "outcome": outcome, "action": action, "reason": reason, "changes": changes,
        "notes": need_notes(before, after), "items": items, "hints": hints,
        "injuries": relevant, "facts": retrieve(words), "avoid": avoid, "lead": lead,
    }


def render_brief(b):
    now = b["daytime"]
    before = b.get("daytime_before", now)
    when = f"it was {before} and is now {now}" if before != now else f"it is {now}"
    lines = [f"Place: {b['scenario']}.",
             f"Time: {when}. Time passed: {b.get('elapsed_words', 'a little while')}. Temperature: {b['temp']}."]
    recent = b.get("recent", [])[-2:]
    if recent:
        lines.append("Last two stories (continuity only; never reuse their phrasing):")
        lines += [f"- {t}" for t in recent]
    lines.append(f"Action: {b['action']}.")
    lines.append(f"Result: {RESULT_WORDS.get(b['outcome'], b['outcome'])}.")
    if b["reason"]:
        lines.append(f"Reason (show it in the story, never quote it): {b['reason']}.")
    if b["changes"]:
        lines.append("What changed: " + "; ".join(b["changes"]) + ".")
    if b.get("notes"):
        lines.append("How the player is now: " + "; ".join(b["notes"]) + ".")
    lines.append("Items the story may name: " + (", ".join(b["items"]) or "none") + ".")
    if b.get("injuries"):
        lines.append("Existing injuries (name one only if the action involves it): " + ", ".join(b["injuries"]) + ".")
    if b.get("facts"):
        lines.append("Facts you may use: " + " ".join(b["facts"]))
    if b.get("hints"):
        lines.append("Worth mentioning: " + " ".join(b["hints"]))
    if b.get("avoid"):
        lines.append("Do not begin with: " + "; ".join(b["avoid"]) + ".")
    lines.append("Write: " + b["lead"])
    return "\n".join(lines)


def template_story(brief):
    action = (brief.get("action") or "").strip().rstrip(".")
    usable = (bool(action) and len(action.split()) <= 12
              and not re.match(r"(?i)^(the|player|attempt|try|i)\b", action)
              and not re.search(r"(?i)\b(my|myself|me|i)\b", action))
    if brief["outcome"] == "rejected":
        reason = brief["reason"].replace("the player has", "you have").replace("the player", "you")
        return f"You try, but {reason}."
    verb = action[0].lower() + action[1:] if usable else ""
    if brief["outcome"] == "failure":
        return f"You try to {verb}, but it goes badly." if usable else GENERIC_FAILURE
    if usable:
        return f"You {verb}."
    return TIME_PASSES.get(brief.get("elapsed_words"), "Time passes.")