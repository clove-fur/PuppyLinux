#!/usr/bin/env bash
set -Eeuo pipefail

log() { printf '[verify] %s\n' "$*" >&2; }
fail() { log "$*"; exit 1; }
report_error() { log "Verificatie mislukt op regel $2 (exit $1)."; exit "$1"; }
trap 'report_error "$?" "$LINENO"' ERR
(( $# == 1 )) || fail "Gebruik: ./verify-build.sh pad/naar/puppyarch-1.0-x86_64.iso"
for cmd in xorriso unsquashfs sha256sum cmp; do
    command -v "$cmd" >/dev/null || fail "Ontbrekend commando: $cmd"
done
iso=$(realpath -e -- "$1")
[[ -s $iso && -f $iso ]] || fail "ISO ontbreekt of is leeg."
if [[ -f $iso.sha256 ]]; then
    (cd -- "$(dirname -- "$iso")" && sha256sum -c --strict -- "$(basename -- "$iso").sha256")
fi
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
xorriso -indev "$iso" -report_el_torito plain -report_system_area plain > "$work/boot.txt"
rg_cmd='grep'
if command -v rg >/dev/null; then rg_cmd='rg'; fi
"$rg_cmd" -q '^El Torito boot img.*BIOS.* y ' "$work/boot.txt" || fail "De ISO mist een bootbare BIOS-entry."
"$rg_cmd" -q '^El Torito boot img.*UEFI.* y ' "$work/boot.txt" || fail "De ISO mist een bootbare UEFI-entry."

# Bootpad, kernel en initramfs moeten overeenkomen met de loader-entries.
xorriso -osirrox on -indev "$iso" \
    -extract /puppy/x86_64/airootfs.sfs "$work/root.sfs" \
    -extract /puppy/boot/x86_64/vmlinuz-linux "$work/kernel" \
    -extract /puppy/boot/x86_64/initramfs-linux.img "$work/initramfs"
[[ -s "$work/kernel" && -s "$work/initramfs" && -s "$work/root.sfs" ]] || fail "De ISO mist bootbestanden."

profile=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)/archiso/airootfs
files=(
    etc/os-release etc/lsb-release etc/systemd/zram-generator.conf
    etc/sysctl.d/90-puppyarch-memory.conf etc/sysusers.d/puppyarch-live.conf
    etc/polkit-1/rules.d/49-puppyarch-live.rules
    usr/local/bin/puppyarch-installer usr/local/lib/puppyarch/install-backend
    usr/local/lib/puppyarch/installer_common.py
    usr/local/lib/puppyarch/desktops/hyprland.lua
    usr/share/pixmaps/puppyarch-logo.png
    usr/share/applications/puppyarch-installer.desktop
    usr/share/applications/puppyarch-appearance.desktop
)
for file in "${files[@]}"; do
    unsquashfs -cat "$work/root.sfs" "$file" > "$work/value"
    cmp -- "$work/value" "$profile/$file" || fail "Live-bestand wijkt af: $file"
done
unsquashfs -ll "$work/root.sfs" > "$work/files.txt"
for path in usr/local/bin/puppyarch-installer usr/local/lib/puppyarch/install-backend; do
    "$rg_cmd" -q "^-rwxr-xr-x[[:space:]].*/$path$" "$work/files.txt" || fail "Niet uitvoerbaar: $path"
done
"$rg_cmd" -q '/etc/systemd/system/display-manager.service -> /usr/lib/systemd/system/lightdm.service$' "$work/files.txt" ||
    fail "LightDM is niet ingeschakeld."
log "ISO-structuur, BIOS/UEFI-entries en live-overlay geverifieerd."
