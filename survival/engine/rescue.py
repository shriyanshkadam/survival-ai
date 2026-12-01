import random
import re

BASE_CHANCE = {
    "dense forest": 0.70, "desert highway": 0.90, "mountain ridge": 0.65,
    "snowy valley": 0.65, "frozen lake shore": 0.75, "remote island": 0.80,
}
CAUSE_BONUS = {"vehicle breakdown": 0.05, "plane crash": 0.10, "wandered off-trail": -0.05}
CAP = 0.95
WINDOW_DAYS = (1, 3)
SIGNAL_BOOST = 1.5
SIGNAL_RE = re.compile(r"\b(signal\w*|sos|smoke|flare\w*|mirror|whistle\w*|distress)\b", re.I)


class RescuePlan:
    def __init__(self, setting, cause, seed):
        self.rng = random.Random(seed * 7919 + 13)
        self.window_days = self.rng.randint(*WINDOW_DAYS)
        self.total_chance = min(CAP, max(0.3, BASE_CHANCE.get(setting, 0.7) + CAUSE_BONUS.get(cause, 0.0)))
        self.day_chance = 1 - (1 - self.total_chance) ** (1 / self.window_days)
        self.next_roll_day = 1
        self.boost = False
        self.signaled = False
        self.result = None
        self.found_day = None

    def note_action(self, text, outcome):
        if outcome == "success" and SIGNAL_RE.search(text or ""):
            self.boost = True
            self.signaled = True

    def advance(self, elapsed_minutes):
        last = min(elapsed_minutes // 1440, self.window_days)
        while self.result is None and self.next_roll_day <= last:
            chance = min(CAP, self.day_chance * (SIGNAL_BOOST if self.boost else 1.0))
            self.boost = False
            if self.rng.random() < chance:
                self.result, self.found_day = "rescued", self.next_roll_day
            self.next_roll_day += 1
        if self.result is None and self.next_roll_day > self.window_days:
            self.result = "called_off"
        return self.result