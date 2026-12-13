#!/usr/bin/env bash
# shellcheck disable=SC2034
# Omarchy AI OS — archiso profile definition (releng-based, BIOS + UEFI)

iso_name="omarchy-ai-os"
iso_label="OMARCHY_AI_$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y%m)"
iso_publisher="Omarchy AI OS <https://github.com/oJayden1/omarchy-ai-os>"
iso_application="Omarchy AI OS Live/Install ISO"
iso_version="$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y.%m.%d)"
install_dir="arch"
buildmodes=('iso')
bootmodes=('bios.syslinux' 'uefi.systemd-boot')
arch="x86_64"
pacman_conf="pacman.conf"
airootfs_image_type="squashfs"
airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '15' '-b' '1M')
bootstrap_tarball_compression=('zstd' '-c' '-T0' '--auto-threads=logical' '--long' '-19')
file_permissions=(
  ["/etc/shadow"]="0:0:400"
  ["/etc/gshadow"]="0:0:400"
  ["/etc/sudoers.d/pilot"]="0:0:440"
  ["/root"]="0:0:750"
  ["/root/customize_airootfs.sh"]="0:0:755"
  ["/usr/local/bin/install-to-disk"]="0:0:755"
  ["/usr/local/lib/os-agentd/init-token.sh"]="0:0:755"
)
