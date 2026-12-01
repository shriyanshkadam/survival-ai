import os

from survival.llm.fallback import FallbackLLM
from survival.llm.openai_compat import OpenAICompatLLM

GROQ = "https://api.groq.com/openai/v1"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai"
NVIDIA = "https://integrate.api.nvidia.com/v1"

# name, base URL, key variable in .env, model, extra settings, token padding
PROVIDERS = [
    ("groq-gpt-oss-20b", GROQ, "GROQ_API_KEY", "openai/gpt-oss-20b", {"reasoning_effort": "low"}, 1000),
    ("groq-gpt-oss-120b", GROQ, "GROQ_API_KEY", "openai/gpt-oss-120b", {"reasoning_effort": "low"}, 1000),
    ("groq-qwen", GROQ, "GROQ_API_KEY", "qwen/qwen3.8-27b", {}, 300),
    ("nvidia-bolt", NVIDIA, "NVIDIA_API_KEY", "nvidia/nemotron-3.5-bolt-e4b", {}, 800),
    ("nvidia-laguna", NVIDIA, "NVIDIA_API_KEY", "poolside/laguna-xs-2.1", {}, 800),
    ("nvidia-ising", NVIDIA, "NVIDIA_API_KEY", "nvidia/ising-calibration-1.5-31b", {}, 800),
    ("nvidia-nano-omni", NVIDIA, "NVIDIA_API_KEY", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning", {}, 1000),
    ("gemini-flash-lite-latest", GEMINI, "GEMINI_API_KEY", "gemini-flash-lite-latest", {}, 600),
]

# Roles each model passed in its strict probe (22 Nov 2026).
APPROVED = {
    "groq-gpt-oss-20b": {"checker"},
    "groq-gpt-oss-120b": {"checker"},
    "groq-qwen": {"checker"},
    "nvidia-bolt": {"guard", "engine"},
    "nvidia-laguna": {"checker", "engine"},
    "nvidia-ising": {"guard", "checker"},
    "nvidia-nano-omni": {"engine"},
    "gemini-flash-lite-latest": {"checker"},
}

# Deliberate exceptions: (model, role) -> why it is allowed without a pass.
WAIVERS = {
    ("groq-gpt-oss-20b", "narrator"): "current narrator; 11/13 on the narrator probe, no model passed it",
    ("groq-qwen", "narrator"): "11/13 on the narrator probe, no model passed it",
    ("groq-gpt-oss-120b", "guard"): "assigned by decision; no guard probe score yet",
    ("nvidia-bolt", "narrator"): "12/13 on the narrator probe; last-resort fallback by decision",
    ("nvidia-bolt", "checker"): "0.86 on the checker probe, just under 0.90; last-resort fallback by decision",
    ("nvidia-laguna", "guard"): "100% accuracy, p95 3.7s vs 3.0s limit"
}

ROLES = {
    "narrator": ["groq-gpt-oss-20b", "groq-qwen"],
    "guard": ["groq-gpt-oss-120b", "nvidia-ising"],
    "checker": ["groq-qwen", "nvidia-laguna", "gemini-flash-lite-latest"],
    "engine": ["nvidia-laguna", "nvidia-nano-omni"],
}
GLOBAL_POOL = ["nvidia-bolt"]
NO_GLOBAL = {"guard"}


def chain(role):
    names = list(ROLES[role])
    if role not in NO_GLOBAL:
        names += [n for n in GLOBAL_POOL if n not in names]
    return names


def _build(names, label):
    by_name = {p[0]: p for p in PROVIDERS}
    providers = []
    for name in names:
        _, url, key_var, model, extra, padding = by_name[name]
        key = os.environ.get(key_var)
        if key:
            providers.append(OpenAICompatLLM(name, url, key, model, extra, padding))
    if not providers:
        raise ValueError(f"No API keys found for the {label} role. Check .env")
    return FallbackLLM(providers)


def build_llm(order=None):
    return _build(order or chain("narrator"), "narrator")


def build_guard_llm():
    return _build(chain("guard"), "guard")


def build_checker_llm():
    return _build(chain("checker"), "checker")


def build_engine_llm():
    return _build(chain("engine"), "engine")