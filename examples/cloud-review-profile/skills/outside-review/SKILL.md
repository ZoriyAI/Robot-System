---
name: outside-review
description: Review one task the operator approved for external reading.
---

# Review an approved task

1. Call `cloud_task_read` with the full task ID supplied by the operator.
2. Compare the returned task ID and keep its SHA-256 with your notes.
3. Check the requested evidence and state the conclusion in a few sentences.
4. Return the task ID, SHA-256, conclusion and sources. Report unavailable evidence explicitly.
