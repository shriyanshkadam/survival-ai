Decision 1: Rejected actions do not cost a turn, because anyone can make innocent mistakes and they should not be punished for them.

Decision 2: Repeated attempts to jailbreak will be caught by a detector looking for active security bypasses, whereas repeated innocent mistakes will only trigger hints on how the interface works (Hints part will be implemented at the final stage of development).

Decision 3: To prevent inconsistencies, base ranges for capacity are given to different types of storage, to be evaluated by the LLM.

Decision 4: To prevent unrealistic damage based on injuries, specific ranges are set for each injury type according to its severity. The LLM evaluates the injury type, and a random amount of damage corresponding to that severity is dealt to the player.

Decision 5: To bypass rate limits for now, multiple fallback LLMs have been added.

Decision 6: To keep track of elapsed in-game time, a clock module has been added, which will be crucial later down the line, this clock is base of a major part of the game.

Decision 7: To make survival mechanics more realistic, three core attributes have been added: food, water, and warmth.

Decision 8 (Major Decision): To keep the LLM dynamic and ready for every situation that varies per session—since it is impossible to hardcode every possible event in a dictionary—another LLM pipeline with a RAG backend will be added. If an event occurs that is not in the existing dictionary, the RAG-backed LLM will fetch factual data, create a cached JSON logging the scenario, pass it through the engine, and let the narrator LLM generate the story. This keeps the project flexible for any scenario within the constraints of the starting scenario, making each playthrough unique (Yet to be implemented).

Decision 9: Make text bolder and larger for better visibility in bright sky times(like day)

Decision 10: Overhaul the GUI for better aesthetics and more visually appealing

Decision 11: Add LLM based guardrails for checking and flagging sexual, minor related, distress and jailbreak inputs and outputs(output part yet to be implemented)

Decision 12: Rework the warmth to temperature

Decision 13: Parser supervisor (NOT YET IMPLEMENTED)
A second stage after the action parser checks the parsed intent against the inventory and the player's words, for example an action that needs a tool the player does not have. It can only propose a corrected intent. The engine still validates everything and the LLM never changes numbers or rolls.

Decision 14: Briefer between engine and narrator
A plain-code step turns the engine's result into a short brief: what happened, what changed, what did not happen and a player-safe reason, which items may be named, and facts from a small lookup over the engine's own tables.

Decision 15: Ending: Added an Ending to complete the gameplay loop. As the player starts the scenario, the game will roll a predetermined chance of rescue which is based on the scenario itself, and the player needs to work actively towards signaling actions in order to increase their rescue chance. After 2-3 in-game days, the player will either get rescued or the rescue gets called off. If the rescue gets called off, the game will end in a loss.