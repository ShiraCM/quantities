#!/bin/zsh
# Copies the shared Python files next to the page, so the page uses exactly the same counting as the command line.
cd "$(dirname "$0")" && cp ../measure.py ../standard.py ../boq_core.py ../lang.py ../describe.py ../symbols.py ../pdfread.py py/ && echo copied
# After changing any file here, raise the ?v= number in index.html (style.css, app.js), app.js (worker.js)
# and worker.js (py files) together, so browsers fetch the new copies instead of old ones.
