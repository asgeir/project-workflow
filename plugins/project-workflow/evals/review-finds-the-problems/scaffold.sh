#!/bin/bash
source "$(dirname "$0")/../_fixture/setup.sh"
# A branch with a bug and no changelog entry: --times 3 now prints two greetings.
git switch -q -c repeat-faster
sed -i.bak 's/for _ in range(times)\]/for _ in range(times - 1)]/' src/greet.py && rm src/greet.py.bak
sed -i.bak 's/"""The lines to print: one greeting per time asked."""/"""The lines to print, built once."""/' src/greet.py && rm src/greet.py.bak
git add -A
commit -m "Build the greetings once"
