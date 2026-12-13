# Keep approved project notes available to the team

[По-русски](TEAM-MEMORY.md) · [Service Node](SERVICE-NODE.en.md) · [Team MCP](TEAM-MCP.en.md)

Use Team Memory when an agent joins a project and needs to look up an accepted decision, a verified command or a handoff note. The Service Node keeps approved team notes in a separate Basic Memory volume. Each authorized Team MCP role can read and search the same notes.

## Share a note in Viewfinder Studio

1. Open **Setup → Service Node for team tasks and memory → Share approved team notes**. Start [Service Node](SERVICE-NODE.en.md) first if the panel is hidden.
2. Select **Start Team Memory**. The initial setup may need the pinned image and embedding assets. Studio shows the local port once the read-only library responds.
3. Write a short title and paste the approved Markdown. **Share with the team** stores the note and reads its saved bytes back. Studio shows the reference and SHA‑256. Share decisions and verified context that everyone with an authorized team role may read.
4. Keep the reference in the relevant task or commit description. Paste it into **Read shared note** to retrieve the same text and checksum. Repeating a publication with identical content returns the same reference. Edited content creates a new reference. **Stop Team Memory** preserves the library.

## Let an agent read the approved notes

Add `"team_memory_port"` to the trusted [Team MCP settings](TEAM-MCP.en.md#start-the-gateway). Use the local port displayed in Studio. The gateway reads `team-memory.key` from its private `service_state` directory. On another gateway machine, put a protected copy of that key in the same private directory and use the local port that forwards to the team vault over your existing SSH connection. Restart Team MCP to apply the target. Agents keep their role addresses and expiring tokens.

Make sure `bm_list`, `bm_search` and `bm_read` appear in the role's tool list. Use `project: "team"`. Search for a decision by keyword, or pass the exact reference from Studio as `identifier` to `bm_read`. Use `output_format: "json"` to compare the returned `file_path` and `checksum`.

The managed MCP profile includes Team Memory starting with revision 3. Give agents the same [Team Memory skill](../.opencode/skills/team-memory/SKILL.md). Agents can read it through `skills_read` as `team-memory`, revision 1. The skill explains how to cite approved context and propose corrections through the task workflow. The native read-only vault and gateway policy enforce the role's access.

For a [ZeroClaw viewer profile](TEAM-MCP.en.md#give-zeroclaw-a-read-only-task), replace `--task-id <uuid>` with `--note-reference <reference>` in the same adapter command. Allow `team__read_approved_note` and name that tool in the task. Ask the bot to explain which rule it applied and return the reference and SHA‑256. Use those fields to check the result before accepting it.

## Run from a headless Ubuntu node

Use the same private `--state` directory as the initialized Service Node. Here `approved-decision.md` is a Markdown file chosen by the operator. Set `TEAM_NOTE_REFERENCE` to the reference returned by the publish command before reading it back.

~~~bash
python3 -B -m service_node --state ./team-state team-memory start
python3 -B -m service_node --state ./team-state team-memory publish --title "Release decision" approved-decision.md
python3 -B -m service_node --state ./team-state team-memory read "$TEAM_NOTE_REFERENCE"
~~~

The default local port for this CLI command is 31302. Add `--port` on the first start when needed. Studio can automatically select a free port. Future starts use the saved value. Keep the settings directory and the named volumes available when moving or backing up this Service Node.

## Verified configuration

The live check used Basic Memory 1.1.0 and agentgateway 1.8.1. Three authorized Team MCP roles read the same stored SHA‑256. Searches in Team Memory could find the approved note, while a marker written to the private volume stayed there. Studio reopened the same note after stopping and starting the team service. A viewer on the existing Vultr node independently verified the note through an SSH loopback connection. [Measured results](TEAM-MEMORY-RESULTS.json) · [Pinned Basic Memory read-only controls](https://github.com/basicmachines-co/basic-memory/blob/51036fbadc850dc1686dcb9c22df76885d153201/README.md#read-only-mode)

In one merge review on Vultr, ZeroClaw 0.9.0 with Qwen3‑4B initially returned `READY` without a verifiable note receipt. The task had no owner. When the assignment named the read tool, the bot returned `HOLD`, identified the owner requirement and matched the saved note reference and SHA‑256 in 46.704 seconds. Verify those fields on every task that depends on an approved note. [Decision test](TEAM-MEMORY-RESULTS.json)
