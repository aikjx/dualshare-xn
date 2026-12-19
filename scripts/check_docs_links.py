#!/usr/bin/env python3
"""Check relative Markdown links in the repository (stdlib only, offline)."""
import pathlib
import re
import sys
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[1]
LINK_RE = re.compile(r'!?\[[^\]]*\]\(([^)]+)\)')
FENCE_RE = re.compile(r'```.*?```', re.DOTALL)
SKIP_DIRS = {'.git', '__pycache__', '.venv', 'venv', 'dist', 'build', '.pytest_cache'}


def strip_code(text):
    text = FENCE_RE.sub('', text)
    return re.sub(r'`[^`\n]*`', '', text)


def check_target(md, raw):
    target = raw.strip()
    if target.startswith('<') and target.endswith('>'):
        target = target[1:-1]
    target = target.split('#', 1)[0].split('?', 1)[0].strip()
    if not target or '://' in target or target.startswith(('mailto:', 'tel:', '#')):
        return None
    target = urllib.parse.unquote(target)
    resolved = (md.parent / target).resolve()
    try:
        resolved.relative_to(ROOT)
    except ValueError:
        return 'link escapes repository: %s' % raw
    if not resolved.exists():
        return 'missing link target: %s' % raw
    return None


def main():
    issues = []
    count = 0
    for md in sorted(ROOT.rglob('*.md')):
        if any(part in SKIP_DIRS for part in md.parts):
            continue
        text = md.open(encoding='utf-8').read()
        for m in LINK_RE.finditer(strip_code(text)):
            count += 1
            problem = check_target(md, m.group(1))
            if problem:
                issues.append('%s: %s' % (md.relative_to(ROOT).as_posix(), problem))
    for issue in issues:
        print(issue, file=sys.stderr)
    print('Checked %d relative Markdown links across %d files: %s' % (
        count, sum(1 for _ in ROOT.rglob('*.md')), 'OK' if not issues else '%d issue(s)' % len(issues)))
    return 1 if issues else 0


if __name__ == '__main__':
    sys.exit(main())
