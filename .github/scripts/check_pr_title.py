"""Check a PR title against the rules in .github/RULES.md.

Usage: PR_TITLE="✨ feat(webapp1): opis" python .github/scripts/check_pr_title.py
"""

import os
import re
import sys
from pathlib import Path

RULES = Path(__file__).resolve().parent.parent / "RULES.md"


def strip_vs(s: str) -> str:
    # Some keyboards add U+FE0F after an emoji; treat "✨" and "✨️" as the same
    return s.replace("️", "")


def section(text: str, heading: str) -> str:
    m = re.search(rf"^## {heading}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        sys.exit(f"::error::U {RULES.name} nedostaje sekcija '## {heading}'")
    return m.group(1)


def load_rules():
    text = RULES.read_text(encoding="utf-8")
    # Table rows: | ✨ | `feat` | ... |
    types = {t: strip_vs(e) for e, t in
             re.findall(r"^\|\s*(\S+)\s*\|\s*`([a-z]+)`\s*\|", section(text, "Tipovi"), re.M)}
    scopes = re.findall(r"^-\s*`([a-z0-9_-]+)`", section(text, "Scope"), re.M)
    m = re.search(r"Minimalna dužina:\s*(\d+)", section(text, "Naziv PR-a"))
    min_len = int(m.group(1)) if m else 1
    if not types or not scopes:
        sys.exit(f"::error::{RULES.name} nema nijedan tip ili scope")
    return types, scopes, min_len


def check(title: str) -> list[str]:
    types, scopes, min_len = load_rules()
    m = re.fullmatch(r"(\S+) ([a-z]+)\(([a-z0-9_-]+)\): (.+)", strip_vs(title.strip()))
    if not m:
        return ["Naslov nije u formatu '<emoji> <tip>(<scope>): <naziv PR-a>'"]
    emoji, typ, scope, name = m.groups()
    errors = []
    if typ not in types:
        errors.append(f"Nepoznat tip '{typ}'. Dozvoljeni: {', '.join(types)}")
    elif emoji != types[typ]:
        errors.append(f"Za tip '{typ}' emoji mora biti {types[typ]} (dobiveno {emoji})")
    if scope not in scopes:
        errors.append(f"Nepoznat scope '{scope}'. Dozvoljeni: {', '.join(scopes)}")
    if len(name.strip()) < min_len:
        errors.append(f"Naziv PR-a mora imati bar {min_len} znakova")
    return errors


if __name__ == "__main__":
    title = os.environ.get("PR_TITLE", "")
    errors = check(title)
    if errors:
        for e in errors:
            print(f"::error::{e}")
        print(f"Naslov: {title}")
        print(f"Pravila: .github/{RULES.name}")
        sys.exit(1)
    print(f"OK: {title}")
