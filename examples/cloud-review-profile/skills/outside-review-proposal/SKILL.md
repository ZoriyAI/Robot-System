---
name: outside-review-proposal
description: Return a bounded review to an approved task when the gateway advertises cloud_review_submit.
---

# Submit an outside review proposal

1. Read the assigned task by full ID through `cloud_task_read`. Keep the returned task ID and SHA-256.
2. Review the requested material using the approved evidence. Write a short conclusion and list the observed checks.
3. If the gateway offers `cloud_review_submit`, pass the task ID, its SHA-256, a fresh UUID in `submission_id`, the conclusion and evidence. Keep the same submission ID on a retry of the same report.
4. Record the returned receipt ID and SHA-256. The report remains available for the operator to review in Studio.
