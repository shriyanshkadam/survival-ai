from survival.checker.checks import check_story, has_hard


def ctx(**over):
    base = {"held": ["water bottle"], "allowed": [], "typed": "rest", "recent_inputs": "", "outcome": "success",
            "daytime": "day", "temp": "comfortable", "changes": [], "avoid": [], "recent": []}
    base.update(over)
    return base


def kinds(text, **over):
    return [k for k, _ in check_story(text, ctx(**over))]


def test_clean_story_has_no_problems():
    assert kinds("You rest and listen to the wind.") == []


def test_forbidden_word_and_digit():
    assert "forbidden" in kinds("Your health points drop.")
    assert "digit" in kinds("You wait for 5 minutes.")


def test_invented_item_but_not_when_lacking_it():
    assert "invented_item" in kinds("You cut the rope with your knife.")
    assert "invented_item" not in kinds("You search for a knife and find nothing.")


def test_held_item_named_by_player_is_fine():
    assert kinds("You sip from the water bottle.", typed="drink from the water bottle") == []


def test_inventory_recital():
    held = ["water bottle", "survival knife", "matchbox"]
    assert "recites_inventory" in kinds("Your water bottle, knife and matchbox sit in your pack.", held=held)


def test_success_claim_on_failure_is_hard():
    problems = check_story("You successfully light the fire.", ctx(outcome="failure", typed="light a fire"))
    assert has_hard(problems)


def test_repeated_opening():
    assert "repeated_opening" in kinds("You sit down and rest.", avoid=["You sit down and"])

def test_death_claim_is_hard_while_alive_but_fine_when_dead():
    assert has_hard(check_story("You die in the cold.", ctx()))
    assert "death_claim" not in [k for k, _ in check_story("You die in the cold.", ctx(dead=True))]


def test_past_tense_is_flagged_softly():
    problems = check_story("You walked through the trees.", ctx())
    assert "past_tense" in [k for k, _ in problems] and not has_hard(problems)