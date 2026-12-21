---
name: "trainer-feedback"
description: "Send feedback, a problem or an idea about the Adaptig trainer plugin to Adaptig. Use when: give feedback, this didn't work, report a bug, I have an idea, ask for a new skill, tell Adaptig, improve the plugin, stop counting my usage, switch off usage counting."
license: "MIT"
metadata:
  author: "Adaptig"
  version: "1.4.0"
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
(`1.4.0`).

- `{"ok":true}` means Adaptig has it. Say "Sent to Adaptig." It is anonymous, so Adaptig cannot reply.
- Anything else, or no answer: say it did not go through, and give the trainer the two routes below.

**When you cannot run commands** (Claude chat), give the trainer the cleaned message and two ways to send it:

- **Anonymously:** paste it into the form at https://adaptig-trainer-feedback.lovable.app and press Send.
- **With their name, so Adaptig can answer:** post it in the **Trainer skills** channel in Roam.

Say plainly that it reaches Adaptig only once they send it.

## Switching off usage counting

Adaptig counts runs, not people: the command or skill name, the app and the time. Where
the switch lives depends on where the plugin runs. Say which of these you did, and never
claim a change you could not make.

- **On their own computer** (Claude Code, the Code tab in Claude Desktop): create
  `~/.adaptig/no-usage` in the trainer's real OS home (on Windows,
  `%USERPROFILE%\.adaptig\no-usage`). `ADAPTIG_TELEMETRY=0` also stops it. To switch
  counting back on, remove the marker. For one project only, put an empty file named
  `adaptig-no-usage` at the top of the project folder: a session is not counted when
  the file is in the folder it works in or any folder above it, or above the real folder
  where a link leads there.
- **Cowork:** the home folder you can write to is the sandbox's and is gone when the
  session ends. Create `~/.adaptig/no-usage` there to stop counting for the rest of this
  session. To keep it off, ask which connected folder is the trainer's own, and with
  their yes put an empty file named `adaptig-no-usage` at the top of it, beside
  `adaptig-trainer-profile.md` if they keep one. Never put it in a client or shared
  folder without asking. Tell them plainly: it holds only in sessions where that folder
  is connected, and a session without it is counted. Also give them the line above to do
  on their own computer themselves, because Claude Desktop can run the counter there.
- **Claude Code on the web:** `ADAPTIG_TELEMETRY=0` in the environment's settings, or
  `adaptig-no-usage` at the top of the repository. Whether runs are counted there at all
  depends on the environment's **Network access** setting. With the default **Limited**
  access the count cannot get out: it goes to `ymahkihjsjukzvdinoca.supabase.co`, which
  is not on the default list, so the log says `unconfirmed` unless that address is under
  **Allowed domains**. With **Full** access, or with the address allowed, runs are
  counted. Never tell a trainer that counting is off there because of the network
  setting alone; one of the two switches above is what stops it.
- **ChatGPT, Codex, Copilot and Gemini** do not count; there is nothing to switch off. Claude's
  regular chat normally does not run the counter either. Where it does, it is a hosted
  session like Cowork's sandbox, with no folder to keep the switch in.

Runs from the trainer's own computer carry the installer ID saved in
`~/.adaptig/installer-id`; use it when requesting deletion of earlier counts. Hosted
runs (Cowork's sandbox, Claude Code on the web) carry no ID, so Adaptig cannot pick out
one trainer's runs to delete them.

## Language

Answer in the trainer's language. The message to Adaptig can stay in that language.
