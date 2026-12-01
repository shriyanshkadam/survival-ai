import random
from dataclasses import asdict

from survival.engine.events import Event, EventLog
from survival.engine.premise import apply_premise
from survival.engine.rescue import RescuePlan
from survival.engine.rules import resolve
from survival.engine.scenario import roll_scenario
from survival.engine.state import Phase


class Game:
    def __init__(self, seed):
        self.seed = seed
        self.rng = random.Random(seed)
        self.scenario = roll_scenario(self.rng)
        self.state = self.scenario.state
        self.log = EventLog()
        self.rescue = RescuePlan(self.scenario.setting, self.scenario.cause, seed)
        self.strikes = 0
        self.rescue = RescuePlan(self.scenario.setting, self.scenario.cause, seed)

    def environment(self):
        return {"setting": self.scenario.setting, "start_hour": self.scenario.start_hour}

    def play_turn(self, intent, player_input=""):
        apply_premise(player_input, self.state, intent)
        before = self.state.to_dict()
        result = resolve(self.state, intent, self.rng, self.environment())
        self.rescue.note_action(player_input, result.get("outcome"))
        if self.state.phase == Phase.PLAYING:
            found = self.rescue.advance(self.state.elapsed_minutes)
            if found == "rescued":
                self.state.phase = Phase.ESCAPED
            elif found == "called_off":
                self.state.phase = Phase.CALLED_OFF
        self.rescue.note_action(player_input, result.get("outcome"))
        if self.state.phase == Phase.PLAYING:
            found = self.rescue.advance(self.state.elapsed_minutes)
            if found == "rescued":
                self.state.phase = Phase.ESCAPED
            elif found == "called_off":
                self.state.phase = Phase.CALLED_OFF
        self.log.add(Event(
            turn=self.state.turn,
            player_input=player_input,
            changes=asdict(intent),
            ok=result["ok"],
            rejected=result["rejected"],
            state_before=before,
            state_after=self.state.to_dict(),
            outcome=result["outcome"],
        ))
        return result