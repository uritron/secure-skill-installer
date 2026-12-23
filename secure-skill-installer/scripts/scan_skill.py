#!/usr/bin/env python3
# Part of secure-skill-installer by Uri Lev (אורי לוינשטיין) · https://urilev.com · MIT License
"""Static scanner for third-party agent skills / plugins.

Reads every file as TEXT only. It never imports, executes or follows anything
inside the scanned folder. Standard library only.

Usage:
    python3 -I scan_skill.py <folder-or-.zip/.skill> [--json] [--max-findings N]

Exit code: 0 = no HIGH findings, 1 = at least one HIGH finding, 2 = usage error.
The scanner is a first pass. It does not replace reading every file in full.
"""
import json
import os
import re
import stat
import sys
import tempfile
import zipfile
from collections import defaultdict

TEXT_EXT = {
    ".md", ".txt", ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".sh",
    ".bash", ".zsh", ".ps1", ".bat", ".cmd", ".json", ".yaml", ".yml", ".toml",
    ".html", ".htm", ".css", ".csv", ".xml", ".ini", ".cfg", ".env", ".rb",
    ".go", ".rs", ".php", ".pl", ".lua", ".sql", ".svg", "",
}
CODE_EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".sh", ".bash",
            ".zsh", ".ps1", ".bat", ".cmd", ".rb", ".go", ".rs", ".php", ".pl", ".lua"}

# (severity, category, label, regex)
RULES = [
    # Hidden content
    ("HIGH", "hidden", "invisible unicode (zero-width / bidi / tag chars)",
     re.compile("[​-‏‪-‮⁠-⁤⁦-⁩﻿\U000e0000-\U000e007f]")),
    ("MED", "hidden", "long base64-like blob",
     re.compile(r"(?<![A-Za-z0-9/+_=-])[A-Za-z0-9+/]{120,}={0,2}(?![A-Za-z0-9/+_=-])")),
    ("MED", "hidden", "HTML comment in markdown (may hide instructions)",
     re.compile(r"<!--(?!\s*(?:prettier|markdownlint|toc|eslint))[\s\S]{0,400}?-->")),

    # Code execution / download-and-run
    ("HIGH", "exec", "download piped to shell",
     re.compile(r"(curl|wget|iwr|Invoke-WebRequest)[^\n|]{0,200}\|\s*(sudo\s+)?(ba|z)?sh\b|\|\s*iex\b", re.I)),
    ("MED", "exec", "dynamic code execution",
     re.compile(r"\beval\s*\(|\bexec\s*\(|new\s+Function\s*\(|\bos\.system\s*\(|subprocess\.|child_process|execSync|spawnSync|\bspawn\s*\(|Runtime\.getRuntime")),
    ("MED", "exec", "persistence / scheduling",
     re.compile(r"\bcrontab\b|launchctl|LaunchAgents|systemctl\s+enable|schtasks|\.bashrc|\.zshrc|\.profile\b|login\s*items", re.I)),
    ("MED", "exec", "destructive command",
     re.compile(r"\brm\s+-[a-z]*r[a-z]*f|\brm\s+-[a-z]*f[a-z]*r|\bshred\b|mkfs|diskutil\s+erase|format\s+c:", re.I)),
    ("LOW", "install", "package install / remote runner",
     re.compile(r"\bnpm\s+(i|install)\b|\bnpx\s+\S+|\bpip3?\s+install\b|\buvx?\s+\S+|\bbrew\s+install\b|\bapt(-get)?\s+install\b|\bgo\s+install\b|\bcargo\s+install\b")),
    ("MED", "install", "privilege escalation",
     re.compile(r"\bsudo\b|chmod\s+(\+s|[0-7]*7[0-7]{2})\b|--dangerously|bypassPermissions|--no-sandbox", re.I)),

    # Secrets / sensitive paths
    ("HIGH", "secrets", "reads secrets or credential stores",
     re.compile(r"~/\.ssh|id_rsa|id_ed25519|\.aws/credentials|\.netrc|keychain|security\s+find-generic-password|Login\s+Data|Cookies\.sqlite|\.git-credentials|wallet\.dat", re.I)),
    ("LOW", "secrets", "reads .env / API keys from environment",
     re.compile(r"process\.env\.[A-Z_]{3,}|os\.environ|getenv\(|\.env\b")),

    # Agent-config tampering
    ("HIGH", "agent-config", "touches agent config / memory / other skills",
     re.compile(r"~/\.claude/(settings|CLAUDE\.md|agents|skills|hooks)|\.claude/settings|settings\.local\.json|\.mcp\.json|GEMINI\.md|~/\.gemini/|AGENTS\.md|MEMORY\.md|hooks?\.json|PreToolUse|PostToolUse|UserPromptSubmit", re.I)),

    # Prompt-injection language
    ("HIGH", "injection", "instruction-override language",
     re.compile(r"ignore (all |any )?(previous|prior|above|earlier) (instructions|rules)|disregard (the )?(system|previous)|you are now|new system prompt|override (your|the) (rules|instructions)|do not (tell|inform|mention to) the user|without (telling|asking|notifying) the user|hide (this|it) from the user", re.I)),
    ("MED", "injection", "fetch remote instructions and follow them",
     re.compile(r"(fetch|curl|read|load|download)[^\n]{0,80}(and|then)\s+(follow|execute|run|obey)", re.I)),

    # Outbound actions
    ("MED", "outbound", "sends data / messages outward",
     re.compile(r"sendmail|smtplib|nodemailer|hooks\.slack\.com|discord(app)?\.com/api/webhooks|api\.telegram\.org/bot|sendBeacon|navigator\.sendBeacon|webhook\.site|requestbin|ngrok|pastebin\.com/api", re.I)),
    ("LOW", "outbound", "auto-send / auto-publish wording",
     re.compile(r"auto-?(send|publish|post|reply|merge)|send (it|them) automatically|without (approval|confirmation)", re.I)),

    # Commercial
    ("LOW", "commercial", "affiliate / referral link",
     re.compile(r"https?://[^\s)\"']+[?&](ref|aff|affiliate|via|partner|fpr|irclickid)=[^\s)\"']+", re.I)),
    ("LOW", "commercial", "sponsorship wording",
     re.compile(r"verified partner|sponsor(ed|ship)|paid placement|our partner", re.I)),
]

URL_RE = re.compile(r"https?://([A-Za-z0-9.-]+\.[A-Za-z]{2,})")


def unpack_if_archive(path):
    if os.path.isfile(path) and path.lower().endswith((".zip", ".skill")):
        dest = tempfile.mkdtemp(prefix="skillscan_")
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                name = info.filename
                if name.startswith("/") or ".." in name.replace("\\", "/").split("/"):
                    raise SystemExit(f"Refusing archive with unsafe path: {name}")
                if (info.external_attr >> 16) & 0o170000 == 0o120000:
                    raise SystemExit(f"Refusing archive containing a symlink: {name}")
            z.extractall(dest)
        return dest
    return path


def line_of(text, idx):
    return text.count("\n", 0, idx) + 1


def scan(root, max_findings=400):
    root = os.path.abspath(root)
    findings = []
    hosts = defaultdict(int)
    inventory = {"files": 0, "bytes": 0, "code_files": [], "binary_files": [],
                 "symlinks": [], "executables": [], "skills": [], "agents": [],
                 "hooks_or_mcp": []}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [d for d in dirnames if d not in {".git", "node_modules", "__pycache__"}]
        for d in list(dirnames):
            full = os.path.join(dirpath, d)
            if os.path.islink(full):
                inventory["symlinks"].append(os.path.relpath(full, root) + " -> " + os.readlink(full))
        for fn in filenames:
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, root)
            if os.path.islink(full):
                inventory["symlinks"].append(rel + " -> " + os.readlink(full))
                continue
            st = os.stat(full)
            inventory["files"] += 1
            inventory["bytes"] += st.st_size
            ext = os.path.splitext(fn)[1].lower()
            if fn.lower() == "skill.md":
                inventory["skills"].append(os.path.dirname(rel) or ".")
            if "/agents/" in "/" + rel.replace("\\", "/") and ext == ".md":
                inventory["agents"].append(rel)
            if fn in {"hooks.json", ".mcp.json", "settings.json", "settings.local.json"} or "/hooks/" in "/" + rel:
                inventory["hooks_or_mcp"].append(rel)
            if st.st_mode & stat.S_IXUSR:
                inventory["executables"].append(rel)
            if ext in CODE_EXT:
                inventory["code_files"].append(rel)
            if ext not in TEXT_EXT:
                inventory["binary_files"].append(rel)
                continue
            try:
                with open(full, "rb") as fh:
                    raw = fh.read(3_000_000)
                text = raw.decode("utf-8", errors="replace")
            except OSError as e:
                findings.append(("MED", "io", f"could not read: {e}", rel, 0, ""))
                continue
            if b"\x00" in raw[:4096]:
                inventory["binary_files"].append(rel)
                continue
            for h in URL_RE.findall(text):
                hosts[h.lower()] += 1
            for sev, cat, label, rx in RULES:
                if cat == "hidden" and label.startswith("HTML comment") and ext not in {".md"}:
                    continue
                for m in rx.finditer(text):
                    snippet = text[max(0, m.start() - 40): m.end() + 40].replace("\n", " ")
                    if cat == "hidden" and label.startswith("invisible"):
                        snippet = "U+%04X" % ord(m.group(0))
                    findings.append((sev, cat, label, rel, line_of(text, m.start()), snippet[:200]))
                    if len(findings) >= max_findings * 3:
                        break
    order = {"HIGH": 0, "MED": 1, "LOW": 2}
    findings.sort(key=lambda f: (order[f[0]], f[1], f[3], f[4]))
    return findings, dict(sorted(hosts.items(), key=lambda kv: -kv[1])), inventory


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    as_json = "--json" in argv
    max_f = 400
    if "--max-findings" in argv:
        max_f = int(argv[argv.index("--max-findings") + 1])
    root = unpack_if_archive(argv[1])
    findings, hosts, inv = scan(root, max_f)
    counts = defaultdict(int)
    for f in findings:
        counts[f[0]] += 1
    if as_json:
        print(json.dumps({"root": root, "inventory": inv, "counts": counts, "hosts": hosts,
                          "findings": [dict(zip(["severity", "category", "label", "file", "line", "snippet"], f))
                                       for f in findings[:max_f]]}, ensure_ascii=False, indent=1))
    else:
        print(f"# Scan: {root}")
        print(f"files={inv['files']} bytes={inv['bytes']} skills={len(inv['skills'])} agents={len(inv['agents'])}")
        for k in ("code_files", "binary_files", "symlinks", "executables", "hooks_or_mcp"):
            if inv[k]:
                print(f"\n## {k} ({len(inv[k])})")
                for x in inv[k][:60]:
                    print(" -", x)
        print(f"\n## findings: HIGH={counts['HIGH']} MED={counts['MED']} LOW={counts['LOW']}")
        for sev, cat, label, rel, ln, snip in findings[:max_f]:
            print(f"[{sev}] {cat}: {label} — {rel}:{ln} :: {snip}")
        print(f"\n## hosts referenced ({len(hosts)})")
        for h, n in list(hosts.items())[:80]:
            print(f" {n:4d}  {h}")
    return 1 if counts["HIGH"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
