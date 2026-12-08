#!/bin/zsh
# Copies the shared Python files next to the page, so the page uses exactly the same counting as the command line.
cd "$(dirname "$0")" && cp ../measure.py ../standard.py ../boq_core.py ../lang.py ../describe.py ../symbols.py py/ && echo copied
