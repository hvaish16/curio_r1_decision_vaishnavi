# AI use

| agent and model | what you used it for | which files / parts |
|---|---|---|
| GitHub Copilot (Agent mode, Copilot Fusion, mai-code-2-flash) | explaining the task, writing and fixing code, writing test scripts | decision.py, test_mine.py, evaluate.py |
| Claude (chat) | Python and Git setup, explaining the task and code, planning, suggesting prompts and test cases, spotting mistakes, help with the write-up | AGENTS.md, prompts, writeup.md, this file |

How you split the work before handing it to the agent:
First I asked it to explain the task without editing. Then parse_mission on its own, then the rest of check_rules and decide after reading its plan, then tests and evaluation.

One thing the agent got wrong, and how you caught it:
It said the robot should photograph the red cup in s6, but the instruction only says "the cup". I asked Copilot to check the file, and it agreed.

One part you wrote or rewrote fully yourself, and why:
The repeated-failed-move check in check_rules, so I would understand one part well. Claude explained the logic; I then wrote it, and fixed my bug ("failure" instead of "failed"). Copilot later edited it to handle unusual data and added the other checks around it.

If you used a mock instead of a real model (Decision track), say which behaviour you tested without one:
I used no model or mock. All behaviour is plain Python rules.