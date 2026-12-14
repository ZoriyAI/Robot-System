---
name: signed-outside-review
description: Read an assigned task and return one report using the report ID from a signed Robot-System invitation.
---

# Return a report from a signed invitation

1. Use the provided Team MCP connection and the assigned task ID. Read it with cloud_task_read and keep the returned SHA-256.
2. Check the task against the available approved evidence. Write a short conclusion and up to six concise observations.
3. Call cloud_review_submit with the assigned task ID, the returned task SHA-256 and the submission ID supplied with the invitation. Keep the same exact report text and submission ID on a retry.
4. Return the receipt ID and SHA-256 from the verified tool result. If access was withdrawn, or the token has expired, ask the operator to check the invitation.
