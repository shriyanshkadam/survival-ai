from survival.engine.state import Phase
from survival.llm.base import LLMUnavailable

ENDING_STYLE = (
    "You are the narrator of a realistic survival game. Write the closing of the story in second person, "
    "2 or 3 short sentences in plain simple words. No metaphors, no jokes, no numbers, no game words. "
    "Use only the facts given and never invent people, items or places beyond them."
)
FALLBACK = {
    "rescued": "Voices carry through the quiet, then footsteps. A search team has found you, and you are safe.",
    "called_off": "No one comes. The days pass and the last hope of rescue fades. You are on your own now, "
                  "and the story ends here.",
}
KEYS = {Phase.ESCAPED: "rescued", Phase.CALLED_OFF: "called_off"}


def ending_facts(game):
    sc, s, r = game.scenario, game.state, game.rescue
    how = "a search team found the player" if r.result == "rescued" else "the search was called off and no one came"
    lines = [f"Scenario: {sc.character}, {sc.setting}, {sc.cause}.",
             f"How it ended: {how}.",
             f"Days since the start: {max(1, s.elapsed_minutes // 1440)}.",
             f"Injuries: {', '.join(s.injuries) or 'none'}."]
    if r.signaled:
        lines.append("The player had tried to signal for help.")
    return "\n".join(lines)


def narrate_ending(llm, game):
    key = KEYS.get(game.state.phase)
    if key is None:
        return None
    messages = [{"role": "system", "content": ENDING_STYLE}, {"role": "user", "content": ending_facts(game)}]
    try:
        text = llm.generate(messages, temperature=0.6, max_tokens=200).strip()
    except LLMUnavailable:
        text = ""
    return text or FALLBACK[key]


def why_lines(game):
    sc, r = game.scenario, game.rescue
    pct = round(r.total_chance * 100)
    if r.result == "rescued":
        lines = [f"Rescued after {r.found_day} day{'s' if r.found_day != 1 else ''} of searching."]
    elif r.result == "called_off":
        lines = [f"The search was called off after {r.window_days} day{'s' if r.window_days != 1 else ''}."]
    else:
        lines = [f"You died before the search could end. It would have run for up to {r.window_days} "
                 f"day{'s' if r.window_days != 1 else ''}."]
    lines.append(f"Chance of being found at all: about {pct}% for a {sc.cause} in a {sc.setting}.")
    lines.append("Your signal raised the odds by half for one search day." if r.signaled
                 else "You never signaled, so the search relied on the base odds.")
    return lines