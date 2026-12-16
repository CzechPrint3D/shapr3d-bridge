#!/usr/bin/env python3
"""Block secrets, personal data and large files from entering the repository.

Usage:
    python3 tools/check_leaks.py --staged     # pre-commit hook (default)
    python3 tools/check_leaks.py --tree       # all tracked files in the working tree
    python3 tools/check_leaks.py --history    # every blob in the whole git history (run before any push)

Checks:
  1. gitleaks (if installed) for API keys, tokens, private keys, passwords.
  2. Built-in patterns for personal data: e-mail addresses, user home paths, private / VPN IP addresses,
     private key headers.
  3. Extra machine-specific words from `.git/info/private-patterns` (one regex per line). That file lives inside
     .git, so it is never committed: put names of your own machines, user names, hostnames there.
  4. Files larger than MAX_BYTES.

Exit code 0 = clean, 1 = findings (commit is blocked), 2 = tool error.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

MAX_BYTES = 5 * 1024 * 1024

PATTERNS = {
    "e-mail address": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "home path (macOS)": re.compile(r"/Users/(?!Shared/)[A-Za-z0-9._-]+"),
    "home path (Linux)": re.compile(r"/home/(?!runner/)[A-Za-z0-9._-]+"),
    "home path (Windows)": re.compile(r"[A-Za-z]:\\+Users\\+(?!Public\\)[A-Za-z0-9._ -]+", re.IGNORECASE),
    "private IPv4": re.compile(r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b"),
    "VPN IPv4 (100.64/10)": re.compile(r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}\b"),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "generic secret assignment": re.compile(
        r"(?i)\b(?:api[_-]?key|secret|token|passw(?:or)?d)\b\s*[:=]\s*['\"][^'\"\s]{12,}['\"]"),
}

# Allowed matches (documentation placeholders, attribution lines).
ALLOW = [
    re.compile(r"noreply@anthropic\.com"),
    re.compile(r"\b369857827\+[A-Za-z0-9-]+@users\.noreply\.github\.com\b"),  # public no-reply address of this account
    re.compile(r"[A-Za-z0-9._%+-]+@(?:example\.(?:com|org|net)|[A-Za-z0-9.-]+\.invalid)\b"),
    re.compile(r"/Users/(?:you|user|USERNAME|name)\b"),
    re.compile(r"/home/(?:you|user|USERNAME|name)\b"),
    re.compile(r"(?i)[A-Za-z]:\\+Users\\+(?:you|user|USERNAME|name)\b"),
]

SELF = Path(__file__).resolve()
TEXT_SUFFIX_SKIP = {".png", ".jpg", ".jpeg", ".gif", ".zip", ".gz", ".npz", ".npy", ".pdf", ".ico", ".woff", ".woff2"}


def git(*args: str, input_: bytes | None = None) -> bytes:
    return subprocess.run(["git", *args], check=True, capture_output=True, input=input_).stdout


def repo_root() -> Path:
    return Path(git("rev-parse", "--show-toplevel").decode().strip())


def private_patterns(root: Path) -> list[re.Pattern]:
    f = root / ".git" / "info" / "private-patterns"
    out = []
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                out.append(re.compile(line, re.IGNORECASE))
    return out


def scan_text(name: str, data: bytes, extra: list[re.Pattern]) -> list[str]:
    found = []
    if len(data) > MAX_BYTES:
        found.append(f"{name}: file is {len(data) / 1e6:.1f} MB (limit {MAX_BYTES / 1e6:.0f} MB)")
    if Path(name.split("@")[0]).suffix.lower() in TEXT_SUFFIX_SKIP:
        return found
    if b"\0" in data[:8192]:  # a program: look at its readable strings, where build paths and names hide
        text = "\n".join(m.decode("ascii") for m in re.findall(rb"[\x20-\x7e]{8,}", data))
    else:
        text = data.decode("utf-8", errors="replace")
    for lineno, line in enumerate(text.splitlines(), 1):
        cleaned = line
        for a in ALLOW:
            cleaned = a.sub("", cleaned)
        for label, pat in PATTERNS.items():
            m = pat.search(cleaned)
            if m:
                found.append(f"{name}:{lineno}: {label}: {m.group(0)[:60]!r}")
        for pat in extra:
            m = pat.search(cleaned)
            if m:
                found.append(f"{name}:{lineno}: private pattern: {m.group(0)[:60]!r}")
    return found


def staged_files() -> list[tuple[str, bytes]]:
    names = git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").decode().split("\0")
    return [(n, git("show", f":{n}")) for n in names if n]


def tree_files() -> list[tuple[str, bytes]]:
    names = git("ls-files", "-z").decode().split("\0")
    root = repo_root()
    return [(n, (root / n).read_bytes()) for n in names if n and (root / n).is_file()]


def history_blobs() -> list[tuple[str, bytes]]:
    out = []
    seen = set()
    for line in git("rev-list", "--all", "--objects").decode().splitlines():
        parts = line.split(" ", 1)
        if len(parts) != 2 or parts[0] in seen:
            continue
        sha, name = parts
        if git("cat-file", "-t", sha).decode().strip() != "blob":
            continue
        seen.add(sha)
        out.append((f"{name}@{sha[:8]}", git("cat-file", "-p", sha)))
    # commit messages and author identities are published too
    log = git("log", "--all", "--format=%H%n%an <%ae>%n%cn <%ce>%n%B%n----")
    out.append(("git log (messages, authors)", log))
    return out


def run_gitleaks(mode: str) -> list[str]:
    exe = shutil.which("gitleaks")
    if not exe:
        return ["gitleaks not installed: secret scan incomplete (install: brew install gitleaks / winget install gitleaks)"]
    if mode == "staged":
        cmd = [exe, "git", "--pre-commit", "--staged", "--no-banner", "--no-color", "--redact"]
    elif mode == "history":
        cmd = [exe, "git", "--no-banner", "--no-color", "--redact"]
    else:
        cmd = [exe, "dir", ".", "--no-banner", "--no-color", "--redact"]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=repo_root())
    if r.returncode == 0:
        return []
    return ["gitleaks: " + (r.stdout + r.stderr).strip()[-2000:]]


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--staged", action="store_true")
    g.add_argument("--tree", action="store_true")
    g.add_argument("--history", action="store_true")
    a = ap.parse_args()
    mode = "history" if a.history else "tree" if a.tree else "staged"
    try:
        root = repo_root()
        extra = private_patterns(root)
        files = {"staged": staged_files, "tree": tree_files, "history": history_blobs}[mode]()
    except subprocess.CalledProcessError as e:
        print(f"check_leaks: git failed: {e}", file=sys.stderr)
        return 2
    findings = []
    for name, data in files:
        if Path(name.split("@")[0]).resolve() == SELF or name.split("@")[0] == "tools/check_leaks.py":
            # this file contains the patterns themselves; only check it for private words
            findings += [f for f in scan_text(name, data, extra) if "private pattern" in f]
            continue
        findings += scan_text(name, data, extra)
    gl = run_gitleaks(mode)
    blocking = findings + [x for x in gl if not x.startswith("gitleaks not installed")]
    for x in gl:
        if x.startswith("gitleaks not installed"):
            print("WARNING:", x, file=sys.stderr)
    if blocking:
        print(f"check_leaks ({mode}): {len(blocking)} finding(s) – commit blocked:", file=sys.stderr)
        for f in blocking:
            print("  " + f, file=sys.stderr)
        print("Fix the file, or if it is a false positive add a narrow allow rule in tools/check_leaks.py.",
              file=sys.stderr)
        return 1
    print(f"check_leaks ({mode}): clean ({len(files)} item(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
