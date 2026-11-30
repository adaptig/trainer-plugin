# Trainer plugin

Run the standard-library regression suite with Python 3.9 or newer. The GitHub
Actions matrix additionally runs real browser exports on Windows, Linux and macOS.

ChatGPT and Codex load skills but not slash commands. After changing a file in
`plugins/adaptig-trainer/commands/`, run `python3 tools/build_steps.py` to rewrite its
step skill in `plugins/adaptig-trainer/steps/`; never edit a step by hand. Keep the
version the same in `.claude-plugin/plugin.json` and `.codex-plugin/plugin.json`.

gstack:verify: python3 -B -m unittest discover -s tests -v
