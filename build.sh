#!/usr/bin/env bash
set -Eeuo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
log() { printf '[puppyarch] %s\n' "$*" >&2; }
fail() { log "$*"; exit 1; }
trap 'status=$?; log "Build mislukt op regel $LINENO (exit $status)."; exit "$status"' ERR

(( $# == 0 )) || fail "Gebruik: sudo ./build.sh"
(( EUID == 0 )) || fail "Voer uit als root op een Arch Linux-buildhost."
[[ $(uname -m) == x86_64 ]] || fail "Dit profiel vereist x86_64."
for cmd in mkarchiso pacman xorriso unsquashfs flock cmp; do
    command -v "$cmd" >/dev/null || fail "Ontbrekend commando: $cmd"
done

mkdir -p -- "$root/work" "$root/out"
[[ ! -L "$root/work" && ! -L "$root/out" ]] || fail "work en out mogen geen symlinks zijn."
exec 9>"$root/work/.build.lock"
flock -n 9 || fail "Er draait al een PuppyArch-build."
stage=$(mktemp -d -- "$root/work/build.XXXXXXXX")
cleanup() {
    status=$?
    if (( status == 0 )); then
        rm -rf -- "$stage"
    else
        log "De werkmap voor diagnose is $stage"
    fi
}
trap cleanup EXIT
mkdir -- "$stage/output"
log "Archiso-profiel bouwen."
mkarchiso -v -w "$stage/archiso" -o "$stage/output" "$root/archiso"
iso=puppyarch-1.0-x86_64.iso
"$root/verify-build.sh" "$stage/output/$iso"
(cd -- "$stage/output" && sha256sum -- "$iso" > "$iso.sha256")
mv -fT -- "$stage/output/$iso" "$root/out/$iso"
mv -fT -- "$stage/output/$iso.sha256" "$root/out/$iso.sha256"
log "Gereed: $root/out/$iso"
