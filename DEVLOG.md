## 2026-12-26
- Did: started the task, set up Python, Git, GitHub and Copilot, and wrote parse_mission. Copilot made mistakes in s6 and s3, which Claude pointed out, so I got it to fix them.
- Broke / got stuck on: understanding exactly what to do, and what all the dictionaries were for.
- Next: check_rules, decide and the tests.

## 2026-12-27
- Did: wrote the failed-move check in check_rules, then got Copilot to add the rest and write decide. Ran the demos, made my own tests, did the ablation and worked on the write-up.
- Broke / got stuck on: I had "failure" instead of "failed", so my check never fired. x5 gave up too early and the last-move photo got rejected, both fixed. The reworded note still fails. The first ablation changed nothing, so I added test 5.
- Next: check the README in a fresh clone, make the video and submit.

## 2026-12-28
- Did: fixed the saucer check, recorded the narration and submitted.
- Broke / got stuck on: the saucer check never ran because the code looked for "next to a saucer" instead of "next to saucer". Claude found it.
- Next: wait for results and go through the code properly.