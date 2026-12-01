from survival.llm.factory import APPROVED, GLOBAL_POOL, NO_GLOBAL, PROVIDERS, ROLES, WAIVERS, chain


def test_every_name_exists():
    names = {p[0] for p in PROVIDERS}
    used = set(APPROVED) | set(GLOBAL_POOL) | {n for c in ROLES.values() for n in c}
    assert used <= names


def test_every_assignment_was_approved_or_waived():
    for role in ROLES:
        for name in chain(role):
            assert role in APPROVED.get(name, set()) or (name, role) in WAIVERS, f"{name} not approved for {role}"


def test_no_duplicates_and_at_least_two_models():
    for role in ROLES:
        names = chain(role)
        assert len(names) == len(set(names)) and len(names) >= 2, role


def test_guard_is_protected():
    guard = set(chain("guard"))
    assert "guard" in NO_GLOBAL
    assert not guard & set(GLOBAL_POOL)
    for role in ROLES:
        if role != "guard":
            assert not guard & set(chain(role)), role