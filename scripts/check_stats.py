import json
from collections import Counter
from pathlib import Path

turns = flagged = regen = template = 0
kinds, llm, intent = Counter(), Counter(), Counter()
for path in Path("data/logs").glob("*.jsonl"):
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row.get("kind") == "intent_check":
            intent.update(row.get("problems") or [])
            continue
        if row.get("kind") != "turn":
            continue
        turns += 1
        check = row.get("check") or {}
        problems = check.get("problems") or []
        if problems:
            flagged += 1
            kinds.update(problems)
        if check.get("llm"):
            llm[check["llm"]] += 1
        regen += bool(check.get("regenerated"))
        template += bool(check.get("template"))
print(f"turns {turns}, flagged {flagged}, regenerated {regen}, used template {template}")
print("checker LLM statuses:", dict(llm))
print("rejected before the engine:", dict(intent))
for kind, n in kinds.most_common():
    print(f"  {kind}: {n}")