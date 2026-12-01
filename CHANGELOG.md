# Update log

## v0.1.0 (Ending Update)
**MAIN FEATURES**
- Added endings: a hidden search window of 1 to 3 in-game days is rolled at the start, and the chance of being rescued depends on the starting scenario. A successful signal raises the odds for one search day. Besides dying, you can be rescued or have the search called off, and each ending shows why.
- Added giving up (it asks for confirmation first)
- Reworked "warmth" into temperature (heat raises thirst, cold raises hunger)
- Made sanity recoverable by resting
- Statements that aren't actions, like "I am god" or "lol", now get an in-world reply and cost no turn

**BACKGROUND FEATURES** (Major LLM pipeline improvements)
- Added a briefer between the engine and the narrator for better narrator output
- Added a checker after the narrator that catches wrong or invented details and rewrites the story once
- Added a check after the parser that rejects fantasy or unsourced items before the engine
- Each pipeline now has its own set of LLM models, with one shared last-resort fallback (never used for security)
- Prompt rework for the parser, narrator and guard


## v0.0.2 (Security Update)
**MAIN FEATURE**
- This version has deployed security guardrails which flags any innapropriate, self harm or jailbreak attempts.

**VISUAL FEATURES**
- Now low health causes a red vignette, intensity goes up as health drops
- Low sanity corrupts texts, corruption of text increases as sanity drops

## v0.0.1
**DEBUGGING FEATURE:**
- Session transcript logging: A tool for debugging that creates a transcript file in the `data\logs` folder (off by default).
- Added `/api/version`, which shows the running version

**GUI FEATURES:**
- Better text visibility: Increased font size and font boldness.
- Overhauled skies: split day time into two morning and afternooon(NOTE: This change is visual only). Also added new sky backgrounds and background elements for each sky.


## v0.0.0
**First playable version with:**
- Engine: holds the game rules, validates every change and generates the numbers that the LLM uses to narrate the scenario
- Clock: Logs the time, Crucial for website sky gradient interface and future update
- LLM system: To prevent LLM free limits, multiple fallback LLMs are put in place to create a loop for a smooth scenario flow, all LLMs run on an OpenAI compatible format
- Needs: For realistic difficulty, health, sanity, food, water, warmth are added
- Injuries: For debuffs and punishment for mistakes and a baseline caution
- Inventory: It stores items, It has limited storage based on the character preset
- Items: useful objects that take up inventory space based on their size
- Eating and drinking: consuming items changes your needs
- Scenario: rolls a scenario based on current 3 scenario presets, it contains multiple scenario blocks for scenarios, containing starting injuries, items in inventory and inventory space
- Balance list: it contains every single list based on which engine gives numbers
- Website: a story log, a HUD for your vitals and a clock-based sky gradient
- MockLLM: A deterministic LLM for replicable tests for bugtesting.
- Tests: contains tests for the engine, parser, narrator and fallback chain. Runs on pytest


