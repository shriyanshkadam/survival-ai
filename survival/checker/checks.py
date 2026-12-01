import re

ITEM_STEMS = ("knife", "lighter", "match", "tent", "blanket", "rope", "hatchet", "axe", "flint", "compass", "map",
              "flashlight", "bandage", "radio", "backpack", "canteen", "tarp", "jacket", "glove", "phone",
              "bear spray", "bottle", "energy bar", "rifle", "medkit")
FORBIDDEN = re.compile(r"stabili[sz]ed|\bacute\b|worsening|\btier\b|\brejected\b|\brefused\b|health points"
                       r"|hit points|sanity points|\bengine\b|simulator|\bplayer\b|mechanics?\b|\boutcome\b")
ITEM_NEG = re.compile(r"\b(no|not|nothing|none|without|instead|cannot|can't|couldn't|don't|do not|wish\w*"
                      r"|search\w*|look\w*|reach\w*|rummag\w*|grope\w*|hunt\w*)\b")
SUCCESS = ("you succeed", "successfully", "it works", "you manage to")
FIRE = re.compile(r"\b(fire|fires|flame|flames|campfire|blaze|embers|crackling)\b")
FIRE_INPUT = ("fire", "light", "match", "ignite", "burn", "torch", "flint", "kindle", "spark", "flame")
INJURY = re.compile(r"\b(wrist|ankle|thigh|ribs|forearm|concussion|bleed\w*|wound|sprain\w*|broken)\b")
NIGHT = re.compile(r"\b(night|dusk|moonlight|starlit)\b")
DAY = re.compile(r"\b(sunny|midday|noon|sunlight|daylight|bright sun|sun is high)\b")
DEATH = re.compile(r"\byou (?:die|died|are dead|were killed|have died)\b|\byour (?:last|final) (?:breath|moments?)\b"
                   r"|\bdarkness (?:takes|claims) you\b")
PAST = re.compile(r"^you (?!(?:need|feed|bleed|speed|shed|proceed|heed)\b)(?:\w+ed|stopped|ran|took|felt|saw|sat"
                  r"|stood|lay|slept|woke|went|came|held|made|began|fell|got|found|heard|knew|said|kept|lost|left"
                  r"|threw|caught|broke|drank|ate|had|was|were)\b")
COLD = re.compile(r"\b(shiver\w*|freezing|frozen|chill\w*|icy)\b")
HOT = re.compile(r"\b(sweat\w*|sweltering|scorching|overheat\w*|baking)\b")
HARD = {"forbidden", "digit", "invented_item", "invented_fire", "outcome_mismatch", "unsupported_claim","death_claim"}



def words(text):
    return re.findall(r"[a-z']+", text.lower())


def shingles(text, n=5):
    w = words(text)
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def check_story(text, ctx):
    low = text.lower()
    typed = ctx["typed"].lower()
    typed_all = typed + " " + ctx["recent_inputs"].lower()
    sentences = [s.lower() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
    held = " ".join(ctx["held"]).lower()
    allowed = " ".join(ctx["allowed"]).lower()
    out = []
    m = FORBIDDEN.search(low)
    if m:
        out.append(("forbidden", m.group(0)))
    if re.search(r"\d", text):
        out.append(("digit", ""))
    if len(words(text)) > 110:
        out.append(("too_long", ""))
    unused = []
    for stem in ITEM_STEMS:
        pattern = re.compile(rf"\b{re.escape(stem)}(?:s|es|box)?\b")
        for s in sentences:
            if not pattern.search(s):
                continue
            if stem in held:
                if stem not in typed and stem not in allowed:
                    unused.append(stem)
            elif not ITEM_NEG.search(s):
                out.append(("invented_item", stem))
            break
    if len(unused) >= 3:
        out.append(("recites_inventory", ", ".join(unused)))
    if FIRE.search(low) and not any(w in typed_all for w in FIRE_INPUT):
        out.append(("invented_fire", ""))
    if ctx["outcome"] in ("rejected", "failure") and any(p in low for p in SUCCESS):
        out.append(("outcome_mismatch", ctx["outcome"]))
    if not ctx.get("dead") and DEATH.search(low):
        out.append(("death_claim", DEATH.search(low).group(0)))
    if sentences and PAST.search(sentences[0]):
        out.append(("past_tense", sentences[0][:40]))
    if ctx["daytime"] == "day" and NIGHT.search(low) and not NIGHT.search(typed):
        out.append(("time_mismatch", "night words in the day"))
    if ctx["daytime"] == "night" and DAY.search(low) and not DAY.search(typed):
        out.append(("time_mismatch", "day words at night"))
    if ctx["temp"] in ("hot", "overheating") and COLD.search(low) and not COLD.search(typed):
        out.append(("temp_mismatch", "cold words when hot"))
    if ctx["temp"] in ("cold", "freezing") and HOT.search(low) and not HOT.search(typed):
        out.append(("temp_mismatch", "hot words when cold"))
    injury_ok = INJURY.search(typed) or any(c.startswith(("injured:", "hit the", "treated:")) for c in ctx["changes"])
    if INJURY.search(low) and not injury_ok:
        out.append(("injury_recital", INJURY.search(low).group(0)))
    for start in ctx["avoid"]:
        if low.lstrip().startswith(start.lower()):
            out.append(("repeated_opening", start))
            break
    seen = set()
    for earlier in ctx["recent"][-6:]:
        seen |= shingles(earlier)
    repeated = sorted(shingles(text) & seen)
    if len(repeated) >= 4:
        out.append(("repeated_phrases", " | ".join(repeated[:3])))
    return out


def has_hard(problems):
    return any(kind in HARD for kind, _ in problems)


NOTES = {
    "forbidden": "Do not use the word '{d}'.",
    "digit": "Write no digits.",
    "too_long": "Keep it to 2 or 3 short sentences.",
    "invented_item": "Do not mention a {d} the player does not have, except to say they have none.",
    "recites_inventory": "Do not list items the action did not use.",
    "invented_fire": "No fire, flame or embers appear in the facts.",
    "outcome_mismatch": "The action did not succeed, so do not say it worked.",
    "time_mismatch": "Match the time of day in the facts.",
    "temp_mismatch": "Match the temperature in the facts.",
    "injury_recital": "Do not mention injuries unless this action involves one.",
    "repeated_opening": "Start differently from: {d}.",
    "repeated_phrases": "Avoid repeating these earlier phrases: {d}.",
    "unsupported_claim": "The story says '{d}' but the facts do not support it. Remove it or say what really happened.",
    "death_claim": "The player is still alive: do not say they die, are dead or take a last breath.",
    "past_tense": "Write in the present tense, like 'You walk' and 'The wind drops'.",
}


def fix_note(problems):
    lines = [NOTES[k].format(d=d) for k, d in problems if k in NOTES]
    return ("Rewrite the story with the same facts and fix these problems: " + " ".join(lines)
            + " Reply with only the story.")