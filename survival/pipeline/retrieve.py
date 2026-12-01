import re

from survival.engine.balance import INGEST_PROFILES, KNOWN_INJURIES


TOOL_FACTS = {
    "knife": "A knife cuts cloth, rope, wood and food.",
    "lighter": "A lighter makes a small flame.",
    "matchbox": "Matches make a small flame and fail when wet.",
    "blanket": "A blanket keeps body heat in and can pad or bind a wound.",
    "tent": "A tent gives shelter from wind and rain.",
    "bear spray": "Bear spray drives off animals at close range.",
    "mobile phone": "A phone helps only for signal or light while the battery lasts.",
    "water bottle": "A water bottle holds water and can be refilled when empty.",
}


def ingest_fact(name, effects):
    parts = []
    if effects.get("food", 0) > 0:
        parts.append("fills the stomach a little")
    if effects.get("water", 0) > 0:
        parts.append("quenches thirst")
    if effects.get("water", 0) < 0:
        parts.append("makes thirst worse")
    if effects.get("temp", 0) < 0:
        parts.append("chills the body")
    if effects.get("health", 0) < 0:
        parts.append("makes you sick")
    if effects.get("sanity", 0) < 0:
        parts.append("is unpleasant to eat")
    if "injury" in effects:
        parts.append("can hurt your teeth")
    return f"{name.capitalize()} {', '.join(parts)}." if parts else ""


INGEST_FACTS = {k: f for k, f in ((k, ingest_fact(k, v)) for k, v in INGEST_PROFILES.items()) if f}
INJURY_FACTS = {name: f"A {name} settles with {' or '.join(info['stabilize']['by'])}."
                for name, info in KNOWN_INJURIES.items()}
ALL_FACTS = {**TOOL_FACTS, **INGEST_FACTS, **INJURY_FACTS}


def retrieve(text, limit=3):
    low = (text or "").lower()
    found = [fact for key, fact in ALL_FACTS.items() if re.search(rf"\b{re.escape(key)}s?\b", low)]
    return found[:limit]