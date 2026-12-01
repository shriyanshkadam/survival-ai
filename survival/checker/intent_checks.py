import re

FANTASY = re.compile(r"\b(golden|magic\w*|portal|infinite|immortal\w*|teleport\w*|diamond\w*|mansion|fortress|castle"
                     r"|helicopter|spaceship|potion|wizard|dragon|unicorn|time machine|gold bars?|chrono\w*|reality)\b",
                     re.I)
SOURCE_VERBS = re.compile(r"\b(gather\w*|collect\w*|pick\w*|find\w*|search\w*|forag\w*|scaveng\w*|harvest\w*|dig\w*"
                          r"|cut\w*|chop\w*|break\w*|snap\w*|carv\w*|whittl\w*|sharpen\w*|mak\w+|build\w*|craft\w*"
                          r"|fashion\w*|weav\w*|tie\w*|tying|assembl\w*|fill\w*|tear\w*|tore|rip\w*|strip\w*"
                          r"|skin\w*|catch\w*|salvag\w*|fish\w*)\b")
REJECT = {"fantasy_item", "conjured_item"}
MAX_PRODUCED = 3


def check_intent(text, intent, state=None):
    low = (text or "").lower()
    out = []
    made = list(intent.produces)
    if made and (any(FANTASY.search(n) for n in made) or FANTASY.search(low)):
        out.append(("fantasy_item", made[0]))
    elif made and not intent.consumes and not SOURCE_VERBS.search(low):
        out.append(("conjured_item", made[0]))
    if len(intent.produces) > MAX_PRODUCED:
        del intent.produces[MAX_PRODUCED:]
        intent.new_item_sizes = {k: v for k, v in intent.new_item_sizes.items() if k in intent.produces}
        out.append(("too_many_items", str(len(made))))
    if state is not None and intent.treats:
        base = re.sub(r"\s*\(.*\)\s*$", "", intent.treats).strip().lower()
        match = next((i for i in state.injuries if i.lower() == base), None)
        if match is None and len(base) >= 4:
            match = next((i for i in state.injuries if base in i.lower() or i.lower() in base), None)
        if match and match != intent.treats:
            out.append(("treats_fixed", f"{intent.treats} -> {match}"))
            intent.treats = match
    return out