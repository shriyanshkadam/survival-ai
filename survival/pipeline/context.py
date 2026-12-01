def recent_context(game, count=3, with_story=False, exclude_last=False):
    events = game.log.events[:-1] if exclude_last else game.log.events
    lines = []
    for e in events[-count:]:
        line = f"- turn {e.turn}: player typed '{(e.player_input or '')[:120]}' -> {e.outcome}"
        if with_story and e.narrative:
            line += f". Story: {e.narrative}"
        lines.append(line)
    return "\n".join(lines) or "- (nothing yet)"