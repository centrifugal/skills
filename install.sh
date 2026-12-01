#!/bin/sh
# Installs the Centrifugal agent skills (every skill in skills/, or the ones named with --skill) from GitHub.
#
#   curl -fsSL https://raw.githubusercontent.com/centrifugal/skills/main/install.sh | sh
#   curl -fsSL https://raw.githubusercontent.com/centrifugal/skills/main/install.sh | sh -s -- --skill centrifugo --global
#
# Options:
#   --skill <name>   install this skill (repeatable; default: every skill in the repository)
#   --project        install into this project: ./.claude/skills and ./.agents/skills (default)
#   --global         install for your user: ~/.claude/skills and ~/.agents/skills
#   --claude-only    only the Claude Code folder
#   --agents-only    only the cross-agent folder (.agents/skills: Codex, Cursor, Copilot, Gemini CLI, ...)
#   --ref <ref>      branch or tag to install (default: main)
# Environment: SKILLS_REPO (default centrifugal/skills), SKILLS_TARBALL (a local .tar.gz, for testing).
set -eu

repo="${SKILLS_REPO:-centrifugal/skills}"
ref="main"
scope="project"
targets="claude agents"
want=""

while [ $# -gt 0 ]; do
  case "$1" in
    --skill) shift; want="$want ${1:?--skill needs a value}" ;;
    --project) scope="project" ;;
    --global) scope="global" ;;
    --claude-only) targets="claude" ;;
    --agents-only) targets="agents" ;;
    --ref) shift; ref="${1:?--ref needs a value}" ;;
    -h|--help) sed -n '2,15p' "$0" 2>/dev/null || true; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

if [ "$scope" = "global" ]; then base="$HOME"; else base="$(pwd)"; fi

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT INT TERM

if [ -n "${SKILLS_TARBALL:-}" ]; then
  tar -xzf "$SKILLS_TARBALL" -C "$tmp"
else
  url="https://github.com/$repo/archive/$ref.tar.gz"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$url" | tar -xz -C "$tmp"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO- "$url" | tar -xz -C "$tmp"
  else
    echo "need curl or wget" >&2; exit 1
  fi
fi

# The repository's skills/ directory: the parent of every <name>/SKILL.md.
first="$(find "$tmp" -type f -path '*/skills/*/SKILL.md' ! -path '*/.claude/*' | head -n 1)"
[ -n "$first" ] || { echo "no skills/<name>/SKILL.md found in the download" >&2; exit 1; }
root="$(dirname "$(dirname "$first")")"

if [ -z "$want" ]; then
  for f in "$root"/*/SKILL.md; do want="$want $(basename "$(dirname "$f")")"; done
fi
for name in $want; do
  [ -f "$root/$name/SKILL.md" ] || {
    echo "unknown skill: $name (available: $(cd "$root" && ls -d */ | tr -d / | tr '\n' ' '))" >&2; exit 1; }
done

for name in $want; do
  for t in $targets; do
    case "$t" in
      claude) dest="$base/.claude/skills/$name" ;;
      agents) dest="$base/.agents/skills/$name" ;;
    esac
    mkdir -p "$(dirname "$dest")"
    rm -rf "$dest"
    cp -R "$root/$name" "$dest"
    chmod +x "$dest/scripts/"* 2>/dev/null || true
    echo "installed $name skill -> $dest"
  done
done

if [ "$scope" = "project" ]; then
  echo "Commit the folder(s) above to share the skills with your team, or re-run with --global for all projects."
fi
