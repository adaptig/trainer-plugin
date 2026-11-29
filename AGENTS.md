# Trainer plugin

Run the standard-library regression suite with Python 3.9 or newer. The GitHub
Actions matrix additionally runs real browser exports on Windows, Linux and macOS.

gstack:verify: python3 -B -m unittest discover -s tests -v
