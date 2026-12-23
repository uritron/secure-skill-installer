#!/usr/bin/env bash
# Part of secure-skill-installer by Uri Lev (אורי לוינשטיין) · https://urilev.com · MIT License
# Install already-reviewed skill folders into every local agent on macOS/Linux.
# Usage: bash install_local.sh <skills-dir> [--targets claude,antigravity,gemini] [--agent <agent.md>] [--skip name1,name2]
#   <skills-dir> holds one folder per skill (each with SKILL.md).
# Existing skills with the same name are MOVED to ~/.skill-backups/<timestamp>/ (never deleted).
# This script does not download anything, does not run any skill code and does not touch settings files.
set -euo pipefail

SRC="${1:?usage: install_local.sh <skills-dir> [--targets list] [--agent file.md]}"; shift || true
TARGETS="claude,antigravity,gemini"
AGENT_FILE=""
SKIP=""
while [ $# -gt 0 ]; do
  case "$1" in
    --targets) TARGETS="$2"; shift 2;;
    --agent) AGENT_FILE="$2"; shift 2;;
    --skip) SKIP=",$2,"; shift 2;;
    *) echo "unknown option $1"; exit 2;;
  esac
done

STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP="$HOME/.skill-backups/$STAMP"
declare -a DESTS=()
[[ ",$TARGETS," == *",claude,"* ]]      && DESTS+=("$HOME/.claude/skills")
[[ ",$TARGETS," == *",antigravity,"* ]] && DESTS+=("$HOME/.gemini/config/skills")
[[ ",$TARGETS," == *",antigravity,"* && -d "$HOME/.gemini/antigravity" ]] && DESTS+=("$HOME/.gemini/antigravity/skills")
[[ ",$TARGETS," == *",gemini,"* ]]      && DESTS+=("$HOME/.gemini/skills")

installed=0
for skill in "$SRC"/*/; do
  skill="${skill%/}"; name="$(basename "$skill")"
  [ -f "$skill/SKILL.md" ] || { echo "skip $name (no SKILL.md)"; continue; }
  [[ "$SKIP" == *",$name,"* ]] && { echo "skip $name (--skip)"; continue; }
  for d in "${DESTS[@]}"; do
    mkdir -p "$d"
    if [ -e "$d/$name" ]; then
      mkdir -p "$BACKUP/$(echo "$d" | tr '/' '_')"
      mv "$d/$name" "$BACKUP/$(echo "$d" | tr '/' '_')/$name"
    fi
    cp -R "$skill" "$d/$name"
  done
  installed=$((installed+1))
done

if [ -n "$AGENT_FILE" ] && [[ ",$TARGETS," == *",claude,"* ]]; then
  mkdir -p "$HOME/.claude/agents"
  an="$(basename "$AGENT_FILE")"
  if [ -e "$HOME/.claude/agents/$an" ]; then mkdir -p "$BACKUP/agents"; mv "$HOME/.claude/agents/$an" "$BACKUP/agents/$an"; fi
  cp "$AGENT_FILE" "$HOME/.claude/agents/$an"
  echo "agent installed: ~/.claude/agents/$an"
fi

echo "installed $installed skill(s) into:"; printf '  %s\n' "${DESTS[@]}"
[ -d "$BACKUP" ] && echo "previous versions moved to: $BACKUP"
echo "verify: Claude Code -> /skills | Gemini CLI -> /skills list | Antigravity -> Customizations menu"
