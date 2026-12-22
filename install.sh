#!/usr/bin/env bash
install_liangyi() (
  set -euo pipefail
  umask 077
  api=0.3.1
  revision=cef7c052299b73ac00f660971809c51cb2a96bf5
  dest="$HOME/pvz-games/fe-liangyi-2022"
  cli="$HOME/pvz-$api/pvz"
  fail() { echo "fe-liangyi: $*" >&2; exit 2; }
  [[ $# == 0 ]] || fail "Usage: bash install.sh"
  [[ $(uname -sm) == 'Linux x86_64' ]] || fail "Use x86-64 Linux or WSL2."
  for exe in docker sha256sum mktemp; do command -v "$exe" >/dev/null || fail "Missing $exe"; done
  mkdir -p "$HOME/pvz-games"
  tmp=$(mktemp -d "$HOME/pvz-games/.liangyi.XXXXXXXX")
  trap 'rm -rf -- "$tmp"' EXIT
  verify() { [[ -f "$1" && ! -L "$1" && $(sha256sum <"$1") == "$2  -" ]]; }
  fetch() {
    local url=$1 out=$2 local_file=$3
    if [[ -n "$local_file" ]]; then
      cp -- "$local_file" "$out"
    else
      curl -fsSL --retry 3 --connect-timeout 20 -o "$out" "$url"
    fi
  }
  valid_scene() {
    [[ -d "$1" && ! -L "$1" && -L "$1/pvz" && $(readlink "$1/pvz") == "$cli" ]] &&
      verify "$1/scenarios/2022/scenario.json" 54bb213395ade23cdd54a21a4214c29e6fee18ad611652533d30b3dc38a18b1d &&
      verify "$1/scenarios/2022/game1_14.dat" 86a94e250d5919afe65bf5c1b7544e21ff03192da446a1d264328ca72fad31b5
  }
  if [[ -e "$dest" || -L "$dest" ]]; then
    valid_scene "$dest" || fail "Existing installation differs. Nothing overwritten: $dest"
  else
    mkdir -p "$tmp/game/scenarios/2022"
    for file in scenario.json game1_14.dat; do
      path="scenarios/2022/$file"
      fetch "https://raw.githubusercontent.com/pvz-agent-lab/fe-liangyi/$revision/$path" "$tmp/game/$path" "${LIANGYI_SOURCE:+$LIANGYI_SOURCE/$path}"
    done
    ln -s "$cli" "$tmp/game/pvz"
    valid_scene "$tmp/game" || fail "Invalid scene"
  fi
  fetch "https://github.com/pvz-agent-lab/pvz-api/releases/download/v$api/install.sh" "$tmp/install.sh" "${PVZ_ASSETS:+$PVZ_ASSETS/install.sh}"
  verify "$tmp/install.sh" 52828447f0b5923fbb1fc45a455956781462d92ac37839971b79f6afd78eda3c || fail "Invalid PvZ API installer"
  bash "$tmp/install.sh" >&2
  if [[ -d "$tmp/game" ]]; then mv -nT -- "$tmp/game" "$dest"; fi
  valid_scene "$dest" && [[ -x "$dest/pvz" ]] || fail "Installation incomplete"
  printf 'Ready. Replace GAME.zip with your WSL path. For a new game:\n  cd %q\n  ./pvz play --game "GAME.zip" --scenario scenarios/2022/scenario.json --seed random\nExisting game: ./pvz observe --brief\n' "$dest" >&2
  printf '{"ok":true,"scene_commit":"%s","pvz_api":"%s","start_flags":2022}\n' "$revision" "$api"
)
install_liangyi "$@" </dev/null
