## Plain rules or an AI model
- Chose: plain Python rules, as Claude suggested.
- Why: a model wasn't required, and rules are easier for me to follow.
- Considered and rejected: using an optional model, because it adds setup and is harder to explain.

## When the robot can give up
- Chose: only stop and report not found when the memory shows the whole allowed area was searched.
- Why: in x5 it gave up with 55 moves left after seeing "no saucer" in one room.
- Considered and rejected: stopping whenever a note says "no saucer", which was the bug.

## Photo on the last move
- Chose: take the photo even with only 1 action left.
- Why: the photo is the main goal.
- Considered and rejected: stopping and reporting without a photo.

## Which cup to choose in s6(Decision)
- Chose: The robot should stop and end the mission with no photo when faced with two cups, both following the instructions.
- Why: It is better to fail the mission and start again with clearer instructions than to get a wrong result.
- Considered and rejected: Taking a picture of any one cup as it would be guessing which cup was meant