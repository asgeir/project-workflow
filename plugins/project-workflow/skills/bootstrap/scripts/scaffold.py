#!/usr/bin/env python3
"""Writes the workflow's files into a repository, filled in from a file of answers.

    python3 scaffold.py --answers answers.json --profile cpp-cmake --target /path/to/repo
    python3 scaffold.py --list-keys            # the keys the templates use

The templates are in ../assets/scaffold; {{key}} is replaced by the answer, and
{{#key}}...{{/key}} is kept only when the answer is true (or a non-empty string). "today"
is filled in when it isn't given. The profile (../assets/profiles/NAME.toml) becomes
tools/checks.toml, with the answer's default_branch.

Never overwrites: a file that already exists is left alone, and the filled-in template
is written under the repository's .git/workflow-pending/ instead, to merge by hand.
Prints what it did as JSON. Exits with status 1, writing nothing, when an answer is
missing.
"""

import argparse
import datetime
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
SCAFFOLD = HERE.parent / "assets" / "scaffold"
PROFILES = HERE.parent / "assets" / "profiles"
SECTION = re.compile(r"\{\{#(\w+)\}\}(.*?)\{\{/\1\}\}", re.S)
KEY = re.compile(r"\{\{(\w+)\}\}")
# Files written only when their module's answer is true.
MODULES = {"docs/rough-edges.md": "rough_edges"}


JUNK = {".DS_Store", "Thumbs.db", "__pycache__"}  # left by Finder, Explorer and Python


def templates():
    return sorted(p for p in SCAFFOLD.rglob("*") if p.is_file()
                  and not JUNK & set(p.relative_to(SCAFFOLD).parts) and p.suffix != ".pyc")


def keys():
    found = set()
    for path in templates():
        text = path.read_text(encoding="utf-8")
        found.update(m.group(1) for m in SECTION.finditer(text))
        found.update(KEY.findall(SECTION.sub(lambda m: m.group(2), text)))
    return sorted(found)


def render(text, answers, missing):
    text = SECTION.sub(lambda m: m.group(2) if answers.get(m.group(1)) else "", text)

    def value(m):
        if m.group(1) not in answers:
            missing.add(m.group(1))
            return m.group(0)
        return str(answers[m.group(1)])
    return KEY.sub(value, text)


def git_dir(target):
    out = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=target,
                         capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"{target} isn't a git repository: run `git init` first")
    return pathlib.Path(out.stdout.strip())


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--answers")
    parser.add_argument("--profile")
    parser.add_argument("--target")
    parser.add_argument("--list-keys", action="store_true")
    args = parser.parse_args()
    if args.list_keys:
        print("\n".join(keys() + ["(profiles: " + ", ".join(
            p.stem for p in sorted(PROFILES.glob("*.toml"))) + ")"]))
        return 0
    if not (args.answers and args.profile and args.target):
        parser.error("--answers, --profile and --target are needed")
    answers = json.loads(pathlib.Path(args.answers).read_text(encoding="utf-8"))
    answers.setdefault("today", datetime.date.today().isoformat())
    profile = PROFILES / f"{args.profile}.toml"
    if not profile.exists():
        sys.exit(f"no profile {args.profile!r}; there are: "
                 + ", ".join(p.stem for p in sorted(PROFILES.glob("*.toml"))))
    target = pathlib.Path(args.target).resolve()
    pending_dir = git_dir(target) / "workflow-pending"

    outputs, missing = {}, set()
    for path in templates():
        rel = path.relative_to(SCAFFOLD).as_posix()
        if rel in MODULES and not answers.get(MODULES[rel]):
            continue
        outputs[rel] = (render(path.read_text(encoding="utf-8"), answers, missing),
                        os.access(path, os.X_OK))
    toml = profile.read_text(encoding="utf-8")
    toml = re.sub(r'(?m)^default_branch = ".*"$',
                  f'default_branch = "{answers.get("default_branch", "main")}"', toml)
    outputs["tools/checks.toml"] = (toml, False)
    if missing:
        print(json.dumps({"error": "answers missing", "keys": sorted(missing)}, indent=2))
        return 1

    shutil.rmtree(pending_dir, ignore_errors=True)  # an earlier run's, now stale
    report = {"written": [], "pending": [], "pending_dir": str(pending_dir)}
    for rel, (text, executable) in outputs.items():
        dest = target / rel
        if dest.exists():
            dest = pending_dir / rel
            report["pending"].append(rel)
        else:
            report["written"].append(rel)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        if executable:
            dest.chmod(dest.stat().st_mode | 0o111)
    if not report["pending"] and pending_dir.exists():
        shutil.rmtree(pending_dir)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
