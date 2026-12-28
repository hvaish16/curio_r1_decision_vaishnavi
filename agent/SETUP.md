# Agent setup

## Tools
- Agent and model: GitHub Copilot (Agent mode), Copilot Fusion (mai-code-2-flash)
- Editor and extensions: VS Code, Python, GitHub Copilot
- Python version: 3.15.3
- OS: Windows

## Recreate the environment
Exact commands, from a fresh clone:

```bash
git clone https://github.com/YOUR-USERNAME/curio_r1_decision_vaishnavi.git
cd curio_r1_decision_vaishnavi
python -m pip install -r requirements.txt
python smoke_test.py
```

Then open the folder in VS Code, sign in to GitHub Copilot and use Agent mode.

## Agent instructions and config
| file | what it tells the agent |
|---|---|
| AGENTS.md | work only on Track 2, plain Python rules, one function at a time, explain before editing, keep function names, no hardcoded scenario IDs, explain simply |

## Logs
Exported chat logs are in agent/logs/.

## Screen recording
[LINK HERE](https://drive.google.com/file/d/18nQuQqsdAMJWdxJov_iFpy1bjif6MjQC/view?usp=sharing)