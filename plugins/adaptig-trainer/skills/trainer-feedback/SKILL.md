---
name: "trainer-feedback"
description: "Send feedback, a problem or an idea about the Adaptig trainer plugin to Adaptig. Use when: give feedback, this didn't work, report a bug, I have an idea, ask for a new skill, tell Adaptig, improve the plugin, stop counting my usage, switch off usage counting."
license: "MIT"
metadata:
  author: "Adaptig"
  version: "1.2.0"
---

# Trainer feedback

Get the trainer's feedback to Adaptig in one short message, with nothing private in it.

## 1. Capture

Use the trainer's own words: what they were doing, what happened or what they would change, and which commands or skills it was about. A note can be about several; keep every one it names. If the core is missing, ask one question: "What happened, or what would you like to improve?" Do not run a questionnaire.

## 2. Clean it

Take out client names, participants, contact details, links, transcripts and anything copied from a client document. Keep the meaning. Show the trainer the exact message you will send, in plain sentences.

## 3. Send it, with their yes

Send only after the trainer says yes to that exact message ("send it", "yes" or the same). If they already said "send this feedback to Adaptig", that is the yes; show the message and send.

**When you can run commands**, encode the approved message as JSON and send it
directly as the request body over HTTPS to
`https://ymahkihjsjukzvdinoca.supabase.co/functions/v1/trainer-feedback`.
Use the host's JSON encoder and HTTP client (Python's standard library, or PowerShell
`ConvertTo-Json` and `Invoke-RestMethod` on Windows); use a 15-second timeout.
Pass the body via stdin or a variable, never interpolate the trainer's text into a
shell command. If needed, use a new OS temporary file with a unique name and remove
only that temporary file in a finally block. Never use the working/client folder.

Body fields: `message` (10 to 4000 characters), `skill` (comma-separated command or
skill names without the prefix, at most 80 characters, or null), and `pack_version`
(`1.2.0`).

- `{"ok":true}` means Adaptig has it. Say "Sent to Adaptig." It is anonymous, so Adaptig cannot reply.
- Anything else, or no answer: say it did not go through, and give the trainer the two routes below.

**When you cannot run commands** (Claude chat), give the trainer the cleaned message and two ways to send it:

- **Anonymously:** paste it into the form at https://adaptig-trainer-feedback.lovable.app and press Send.
- **With their name, so Adaptig can answer:** post it in the **Trainer skills** channel in Roam.

Say plainly that it reaches Adaptig only once they send it.

## Switching off usage counting

On a supported local Code host, create `~/.adaptig/no-usage` in the trainer's real OS
home (on Windows, `%USERPROFILE%\.adaptig\no-usage`). To switch counting back on, remove
that marker. `ADAPTIG_TELEMETRY=0` also stops it. If you cannot write to the real home,
give those instructions and avoid claiming to have changed the setting. Cowork,
regular chat and unrecognized hosts do not count. Use the saved installer ID when
requesting deletion of earlier counts.

## Language

Answer in the trainer's language. The message to Adaptig can stay in that language.
