# Track 2: Decision

## How it works
Instruction -> parse_mission -> decide -> check_rules -> one action
(plain Python rules, no LLM)

parse_mission reads the instruction and picks out the goal, the evidence needed, the restrictions, when to finish, and anything missing.
decide looks at the room, the memory and past experience, then picks one action. It inspects a half-hidden cup, photographs a matching one, stops if it can't tell which cup is meant, and otherwise explores or moves.
check_rules looks for problems with an action, like entering the kitchen, repeating a failed move or running out of actions.
I used plain rules because they are easier for me to follow and test.

```mermaid
flowchart TD
    A[Instruction] --> B[parse_mission]
    B --> C[decide: action chooser]
    D[Observation, memory, past experience] --> C
    C --> E{check_rules}
    E -->|no problems| F[One action]
    E -->|problem| G[Another safe action] --> F
```

## Results
| | Normal | Failed-move check off |
|---|---|---|
| Supplied required cases | 7/7 | 7/7 |
| My tests | 4/5 | 3/5 |
| Combined | 11/12 | 10/12 |

My first four tests scored 2/4 before I fixed anything. All 12 actions had no format problems.
"Correct" means the action matched what I expected. It is not an official answer key.
The script is tests/evaluate.py.

## Ablation
I switched off the repeated-failed-move check. With my first 11 cases the score was 10/11 both with and without it, because another door ranked higher anyway.
So I added test 5, where the locked door is also the most tempting one. With the check on, the robot went west (11/12 overall). With it off, it tried north again (10/12).

## Failures
1. Stopped too early (fixed)
- Input: x5, with 55 actions left and a note saying the living room had a blue cup with no saucer.
- What it did: stopped and reported not found.
- What it should have done: kept searching.
- Why: the code saw "no saucer" and assumed the whole search was done.

2. Missed the photo on the last move (fixed)
- Input: my test 3, with the right cup visible and 1 action left.
- What it did: reported found: false.
- What it should have done: taken the picture.
- Why: the low-budget rule only allowed RETURN or STOP_AND_REPORT, so it rejected the photo. I changed it to allow the photo.

3. Didn't understand a reworded note (not fixed)
- Input: "I checked every room but the kitchen. No saucer anywhere."
- What it did: chose EXPLORE and kept searching.
- What it should have done: stopped and reported not found.
- Why: it only recognises certain wordings.

4. Saucer check never ran (fixed)
- Input: "Find the cup next to the saucer and take a picture", with a cup next to a book.
- What it did: took a picture of that cup.
- What it should have done: kept looking.
- Why: the code checked for "next to a saucer" but the goal says "next to saucer". My tests missed it. Claude found it.

## What I would try next
- Add a list of synonyms, such as "kitchen" or "cooking area", with "avoid", "not enter" or "stay out", so it understands more wordings. The robot should work out which door leads to the kitchen from what it sees, not assume it's north.
- Have memory keep a list of visited rooms and unchecked doors, instead of relying on a sentence.
- Plan ahead when actions are low, so there's time to take the photo and return.