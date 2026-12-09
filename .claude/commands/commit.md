---
description: Stage and commit current work with a Conventional Commit message
argument-hint: [optional scope or note]
---
Run `git status` and `git diff --stat`. Make sure no `.env` or secrets are staged.
Write a Conventional Commit message (feat/fix/test/chore/docs, with scope) that describes the change,
using "$ARGUMENTS" as a hint if given. Show me the message, then stage and commit.
