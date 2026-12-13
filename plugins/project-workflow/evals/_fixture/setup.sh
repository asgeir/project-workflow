#!/bin/bash
# Sets up the evals' project, Greet, in the current directory (the run's working
# directory): a git repository with the workflow scaffolded by the plugin's own bootstrap
# script, and a small command. Sourced by each case's scaffold.sh.
set -e
fixture=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
plugin=$(cd "$fixture/../.." && pwd)
commit() { git -c user.name=Eval -c user.email=eval@example.invalid commit -q --no-verify "$@"; }
git init -q -b main .
python3 "$plugin/skills/bootstrap/scripts/scaffold.py" --answers "$fixture/answers.json" \
    --profile generic --target . > /dev/null
cp -R "$fixture/src" .
git add -A
commit -m "Set up Greet"
