import re

USE_TOOLS = {
    "knife": "knife", "lighter": "lighter", "matchbox": "matchbox", "matches": "match", "match": "match",
    "tent": "tent", "blanket": "blanket", "rope": "rope", "hatchet": "hatchet", "axe": "axe",
    "flint": "flint", "compass": "compass", "flashlight": "flashlight", "radio": "radio",
    "phone": "phone", "bear spray": "bear spray", "tarp": "tarp", "bandage": "bandage",
    "canteen": "canteen", "jacket": "jacket", "gloves": "glove",
}
_names = "|".join(sorted(map(re.escape, USE_TOOLS), key=len, reverse=True))
USE_RE = re.compile(r"\b(?:use|using|with|from|via)\s+(?:my |the |a |an |some )?(" + _names + r")\b")
BLADE_RE = re.compile(r"\b(stab\w*|slice\w*|slic\w*|carv\w*|whittl\w*|chop\w*|slash\w*)\b")
FIRE_RE = re.compile(r"\b(light|start|build|make|ignite|kindle)\b[^.]*\bfire\b")
BLADES = ("knife", "hatchet", "axe", "machete", "blade")
FLAMES = ("lighter", "match", "flint")


def holds(state, stem):
    return any(stem in item.lower() for item in state.inventory)


def apply_premise(text, state, intent):
    low = (text or "").lower()
    needed = []
    for m in USE_RE.finditer(low):
        word = m.group(1)
        if not holds(state, USE_TOOLS[word]):
            needed.append(word)
    if BLADE_RE.search(low) and not any(holds(state, b) for b in BLADES):
        needed.append("knife")
    if FIRE_RE.search(low) and not any(holds(state, f) for f in FLAMES):
        needed.append("matchbox")
    for item in needed:
        if item not in intent.requires:
            intent.requires.append(item)
    return needed