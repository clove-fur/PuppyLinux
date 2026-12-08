# Archiso profile configuration
# shellcheck shell=bash
# shellcheck disable=SC2034
# mkarchiso sources this file. Keep its shell options scoped to the caller.
iso_name="puppyarch"
iso_label="PUPPYARCH_1_0"
iso_publisher="PuppyArch Linux"
iso_application="PuppyArch Linux 1.0 (Cocoa) Live"
iso_version="1.0"
install_dir="puppy"
arch="x86_64"
buildmodes=('iso')
bootmodes=('bios.syslinux' 'uefi.systemd-boot')
pacman_conf="pacman.conf"
airootfs_image_type="squashfs"
airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '15' '-b' '256K')
file_permissions=(
    ["/usr/local/bin/puppyarch-installer"]="0:0:755"
    ["/usr/local/lib/puppyarch/install-backend"]="0:0:755"
)
