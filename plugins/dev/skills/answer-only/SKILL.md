---
name: answer-only
description: Answer the user's question without changing anything. Only when the user types /answer-only.
argument-hint: "<question>"
disable-model-invocation: true
---

Answer this question, and change nothing while you do:

$ARGUMENTS

- Do not edit, create, move or delete files, and do not commit, push, install
  or publish anything, even if the answer shows that a change is needed.
- You may read files, search the code, run read-only commands and look things
  up on the web to get the answer right.
- If a fix or change is the natural next step, describe it (with a short code
  snippet if that helps) and stop there; the user will ask for it separately.
- Keep the answer direct: lead with the answer, then only the reasoning or
  evidence the user needs to trust it.
