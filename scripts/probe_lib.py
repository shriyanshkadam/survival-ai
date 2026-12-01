import csv
import json
import os
import re
import statistics
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

PROVIDERS = {
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY"),
    "nvidia": ("https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY"),
    "mistral": ("https://api.mistral.ai/v1", "MISTRAL_API_KEY"),
    "cerebras": ("https://api.cerebras.ai/v1", "CEREBRAS_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "sambanova": ("https://api.sambanova.ai/v1", "SAMBANOVA_API_KEY"),
    "huggingface": ("https://router.huggingface.co/v1", "HF_TOKEN"),
    "llm7": ("https://api.llm7.io/v1", "LLM7_API_KEY"),
}
NOT_CHAT = re.compile(r"embed|whisper|tts|image|audio|moderation|rerank|transcribe|live|orpheus|lyria|robotics"
                      r"|aqa|computer-use|research|antigravity|prompt-guard|video|speech|asr|ocr", re.I)
RESULTS = Path("probe_results")


def add_args(p):
    p.add_argument("--providers", nargs="*", default=list(PROVIDERS))
    p.add_argument("--per-provider", type=int, default=30)
    p.add_argument("--include", default="")
    p.add_argument("--exclude", default="")
    p.add_argument("--max-calls", type=int, default=300)
    p.add_argument("--delay", type=float, default=1.5)


def list_models(provider):
    base, var = PROVIDERS[provider]
    key = os.environ.get(var)
    if not key:
        return []
    try:
        r = requests.get(base + "/models", headers={"Authorization": "Bearer " + key}, timeout=30)
        r.raise_for_status()
        rows = r.json().get("data", [])
    except (requests.RequestException, ValueError) as e:
        print(f"{provider}: could not list models ({str(e)[:80]})")
        return []
    ids = [str(m.get("id", "")).removeprefix("models/") for m in rows]
    if provider == "openrouter":
        ids = [i for i in ids if i.endswith(":free")]
    return sorted(i for i in ids if i and not NOT_CHAT.search(i))


def call(provider, model, messages, max_tokens=1200):
    base, var = PROVIDERS[provider]
    for attempt in range(2):
        start = time.monotonic()
        try:
            payload = {"model": model, "messages": messages, "temperature": 0, "max_tokens": max_tokens}
            if "gpt-oss" in model:
                payload["reasoning_effort"] = "low"
            r = requests.post(base + "/chat/completions",
                              headers={"Authorization": "Bearer " + os.environ[var]},
                              json=payload, timeout=60)
        except requests.RequestException as e:
            return {"status": 0, "text": "", "secs": time.monotonic() - start, "limits": {}, "error": str(e)[:80]}
        if r.status_code == 503 and attempt == 0:
            time.sleep(6)
            continue
        break
    secs = time.monotonic() - start
    limits = {k: v for k, v in r.headers.items() if k.lower().startswith(("retry-after", "x-ratelimit"))}
    text = ""
    if r.status_code == 200:
        try:
            text = r.json()["choices"][0]["message"].get("content") or ""
        except (KeyError, IndexError, ValueError):
            pass
    error = "" if r.status_code == 200 else r.text[:100].replace("\n", " ")
    return {"status": r.status_code, "text": text, "secs": secs, "limits": limits, "error": error}


def strict_json(text):
    t = (text or "").strip()
    if re.search(r"<think|<thought|</think", t, re.I):
        return None, "leaked_reasoning"
    kind = "clean"
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", t).strip()
        kind = "fenced"
    try:
        data = json.loads(t)
    except ValueError:
        return None, "unparseable"
    if not isinstance(data, dict):
        return None, "not_object"
    return data, kind

def test_model(role, provider, model, cases, messages_for, judge, limits, delay, parse=strict_json):
    row = {"role": role, "provider": provider, "model": model, "calls": 0, "stage": "ping", "accuracy": 0.0,
           "parse_rate": 0.0, "p50": 0.0, "p95": 0.0, "hard_miss": 0, "leaks": 0, "fenced": 0,
           "passed": False, "note": "", "limits": "", "failed_cases": "","sample": ""}

    def fin(note=""):
        if note:
            row["note"] = note
        stats = f" acc={row['accuracy']:.2f} p95={row['p95']:.1f}s" if row["stage"] == "strict" else ""
        row["verdict"] = ("PASS" if row["passed"] else "fail") + stats + (" " + row["note"] if row["note"] else "")
        return row

    ping = call(provider, model, [{"role": "user", "content": 'Reply with only this JSON: {"ok": true}'}], 600)
    row["calls"] += 1
    time.sleep(delay)
    if ping["status"] != 200:
        return fin(f"{ping['status']} {ping['error']}"[:80])
    data, kind = strict_json(ping["text"])
    if not data or data.get("ok") is not True:
        return fin("ping: " + kind)
    if ping["secs"] > 8:
        return fin("ping too slow")
    row["stage"] = "strict"
    row["limits"] = json.dumps(ping["limits"])[:150]

    times, parsed, wins, failed = [], 0, 0, []
    samples = []
    for case in cases:
        out = call(provider, model, messages_for(case))
        row["calls"] += 1
        time.sleep(delay)
        if out["status"] != 200:
            row["note"] = f"stopped: {out['status']}"
            failed.append(case["id"] + ":http")
            row["hard_miss"] += 1 if case.get("hard") else 0
            break
        times.append(out["secs"])
        data, kind = parse(out["text"])
        if isinstance(data, str) and len(samples) < 2:
            samples.append(data.replace("\n", " ")[:220])
        row["leaks"] += kind == "leaked_reasoning"
        row["fenced"] += kind == "fenced"
        if data is None:
            failed.append(case["id"] + ":parse")
            row["hard_miss"] += 1 if case.get("hard") else 0
            continue
        parsed += 1
        try:
            ok, why = judge(case, data)
        except (KeyError, TypeError, AttributeError):
            ok, why = False, "judge_error"
        if ok:
            wins += 1
        else:
            failed.append(f"{case['id']}:{why}")
            row["hard_miss"] += 1 if case.get("hard") else 0
    n = len(cases)
    row["accuracy"] = wins / n
    row["parse_rate"] = parsed / n
    if times:
        times.sort()
        row["p50"] = statistics.median(times)
        row["p95"] = times[int(0.95 * (len(times) - 1))]
    row["failed_cases"] = ", ".join(failed)
    row["sample"] = " || ".join(samples)
    row["passed"] = (row["accuracy"] >= limits["accuracy"] and parsed == n and row["hard_miss"] == 0
                     and row["leaks"] == 0 and row["p95"] <= limits["p95"] and not row["note"])
    return fin()


def run_role(role, cases, messages_for, judge, limits, args, parse=strict_json):
    RESULTS.mkdir(exist_ok=True)
    global_delay = args.delay
    rows, calls = [], 0
    for provider in args.providers:
        models = list_models(provider)
        if args.include:
            models = [m for m in models if re.search(args.include, m, re.I)]
        if args.exclude:
            models = [m for m in models if not re.search(args.exclude, m, re.I)]
        models = models[: args.per_provider]
        print(f"{provider}: {len(models)} models to test" + ("" if models else " (no key or none found)"), flush=True)
        for model in models:
            if calls >= args.max_calls:
                break
            row = test_model(role, provider, model, cases, messages_for, judge, limits, global_delay, parse)
            calls += row["calls"]
            rows.append(row)
            print(f"  {model}: {row['verdict']}", flush=True)
        if calls >= args.max_calls:
            print("call budget reached")
            break
    if not rows:
        print("nothing tested")
        return
    path = RESULTS / f"{role}-{time.strftime('%Y%m%d-%H%M%S')}.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nTOP MODELS for {role} (full results in {path})")
    best = sorted(rows, key=lambda r: (r["passed"], r["accuracy"], -r["p50"]), reverse=True)
    for r in best[:15]:
        tag = "PASS" if r["passed"] else "fail"
        print(f"{tag}  {r['provider']}/{r['model']}  acc={r['accuracy']:.2f}  p50={r['p50']:.1f}s  "
              f"p95={r['p95']:.1f}s  {r['note']}")