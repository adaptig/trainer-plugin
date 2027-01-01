# Trainer plugin

Run the standard-library regression suite with Python 3.9 or newer. The GitHub
Actions matrix additionally runs real browser exports on Windows, Linux and macOS.

ChatGPT and Codex load skills but not slash commands. After changing a file in
`plugins/adaptig-trainer/commands/`, run `python3 tools/build_steps.py` to rewrite its
step skill in `plugins/adaptig-trainer/steps/`; never edit a step by hand. Keep the
version the same in `.claude-plugin/plugin.json` and `.codex-plugin/plugin.json`.

Microsoft 365 Copilot takes at most 20 skills in one plugin, and every skill and every
step counts as one. A new command needs room: when it does nothing but start one
skill, add it to `FOLD` in `tools/build_m365.py`, which carries the step inside that
skill in the Microsoft package only.

Microsoft 365 Copilot takes the skills and steps as one uploaded ZIP. After changing
anything in `skills/` or `steps/`, or the version, run `python3 tools/build_m365.py`
to rewrite `microsoft-365/adaptig-trainer.zip` and each skill's own ZIP in
`microsoft-365/skills/`; never edit a ZIP by hand. The Gemini app takes the whole
plugin as one skill: after the same changes, also run `python3 tools/build_gemini.py`
to rewrite `gemini/adaptig-trainer.zip`, and add a new command to its `ORDER`. GitHub
Copilot reads the Claude layout (`.claude-plugin/plugin.json`, `skills/`,
`commands/`) as it is, so do not add a root, `.plugin/` or `.github/plugin/`
`plugin.json` to the plugin.

Usage counting runs from `hooks/hooks.json` through `scripts/count-use.sh`, which hands
over to `scripts/count-use.py` and sends the same count with curl where Python is
missing. Change both together, and keep the README's "What Adaptig counts" and the
`trainer-feedback` skill true to them. Each script has one `counting` decision that knows
every switch-off and is asked before anything is written and again before the send; a
new switch goes there and into `test_every_switch_off_holds_on_both_routes`, never beside
it. The `adaptig-no-usage` file switches counting off from the project folder, the
working folder or any folder above it, as named and from the real folder its links lead
to (on Windows also a drive letter that stands for a folder; where the folder is gone, the
real folder of as much of its name as is still there), and from the top of a folder
connected to the session: its own session's folders where the project or working folder
lies under `/sessions/<session>/`, every session's where neither does; a folder
the session cannot look into answers "cannot tell", which sends nothing, and a folder
that plainly has no file must never do so. The second asking uses nothing the first
learned; keep no cache outside one `counting` call. Tests post to a local endpoint with a temporary home folder; never send a test count
to the real endpoint.

gstack:verify: python3 -B -m unittest discover -s tests -v

<!-- workflow:start -->
## How work moves here

Stamped from one source that the maintainer keeps; an edit made here is overwritten.

1. Start by reading this file, then the open pull requests and issues. Check existing tests and skills first. Watch for recurring mistakes and misleading passes without a reminder.
2. A feature or bug worth a spec gets an issue: objective, requirements, done when.
3. One change, one branch, one writer; others review. Name the branch `<tool>/<issue>-<work>`, as in `codex/400-treehouse`.
4. Local work happens in a worktree; a cloud task uses its own checkout. Remove the worktree when the pull request merges.
5. Open a draft pull request at the first pushed commit and push every finished step, so no work waits on one machine. Keep its description current: done, remaining, decisions, tested, next.
6. Stopping or switching machine: push, update the pull request, then one `hq log handoff` where `hq` is installed.
7. Verify what the user sees on a real example. When fixing a miss, replay it and a case that already worked. Keep recurring lessons in the smallest useful test or skill. Try a second example before sharing a method. Keep private details local and skip extra process for one-offs. The builder never reviews its own work. Claude builds and Codex reviews, or the reverse, against the issue.
8. Merge at a head with green checks, a clean review and documents that match: the same pull request updates every guide, roadmap and issue it makes wrong. Never push to `main`. In this repo the maintainer merges.
<!-- workflow:end -->
