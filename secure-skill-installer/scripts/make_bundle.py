#!/usr/bin/env python3
# Part of secure-skill-installer by Uri Lev (אורי לוינשטיין) · https://urilev.com · MIT License
"""Package reviewed skills for every platform.

Usage:
    python3 -I make_bundle.py <out-dir> <skill-dir> [<skill-dir> ...] [--agent agents/skill-auditor.md] [--name bundle-name]

Produces in <out-dir>:
  - <skill>.skill        one per skill: upload/save to the Claude account (claude.ai web, desktop, Chrome side panel)
  - <bundle>.zip         all skills + install_local.sh (+ agent) for Claude Code / Antigravity / Gemini CLI on the Mac
  - INSTALL_COMMAND.txt  the one-line terminal command to run after downloading the bundle
Evals folders at a skill's root are left out (they are test data, not needed at runtime).
"""
import os
import shutil
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKIP_DIRS = {"__pycache__", "node_modules", ".git"}
SKIP_FILES = {".DS_Store"}


def files_of(skill_dir):
    for dp, dns, fns in os.walk(skill_dir):
        dns[:] = [d for d in dns if d not in SKIP_DIRS and not (dp == skill_dir and d == "evals")]
        for fn in fns:
            if fn in SKIP_FILES or fn.endswith(".pyc"):
                continue
            full = os.path.join(dp, fn)
            if os.path.islink(full):
                raise SystemExit(f"refusing symlink inside skill: {full}")
            yield full


def main(argv):
    args = argv[1:]
    agent = None
    name = "skills-bundle"
    if "--agent" in args:
        i = args.index("--agent"); agent = args[i + 1]; del args[i:i + 2]
    if "--name" in args:
        i = args.index("--name"); name = args[i + 1]; del args[i:i + 2]
    if len(args) < 2:
        print(__doc__); return 2
    out, skills = args[0], args[1:]
    os.makedirs(out, exist_ok=True)
    bundle = os.path.join(out, f"{name}.zip")
    with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED) as bz:
        bz.write(os.path.join(HERE, "install_local.sh"), f"{name}/install_local.sh")
        if agent:
            bz.write(agent, f"{name}/agents/{os.path.basename(agent)}")
        for sd in skills:
            sd = os.path.abspath(sd.rstrip("/"))
            sname = os.path.basename(sd)
            if not os.path.isfile(os.path.join(sd, "SKILL.md")):
                raise SystemExit(f"no SKILL.md in {sd}")
            with zipfile.ZipFile(os.path.join(out, f"{sname}.skill"), "w", zipfile.ZIP_DEFLATED) as sz:
                for f in files_of(sd):
                    rel = os.path.relpath(f, os.path.dirname(sd))
                    sz.write(f, rel)
                    bz.write(f, f"{name}/skills/{rel}")
    agent_flag = f" --agent \"$T/{name}/agents/{os.path.basename(agent)}\"" if agent else ""
    cmd = (f'T=$(mktemp -d) && unzip -q ~/Downloads/{name}.zip -d "$T" && '
           f'bash "$T/{name}/install_local.sh" "$T/{name}/skills"{agent_flag}')
    with open(os.path.join(out, "INSTALL_COMMAND.txt"), "w") as fh:
        fh.write(cmd + "\n")
    print(cmd)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
