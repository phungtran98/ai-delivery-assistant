#!/usr/bin/env bash
set -euo pipefail
cd /opt/delivery-w7
source ./host.env

# Cài đúng kiến trúc Graviton và kiểm tra archive Compose từ upstream.
dnf install -y docker e2fsprogs
install -d /usr/local/lib/docker/cli-plugins /srv/delivery-data /etc/systemd/system/docker.service.d
plugin=/usr/local/lib/docker/cli-plugins/docker-compose
release=https://github.com/docker/compose/releases/download/v2.35.1/docker-compose-linux-aarch64
curl --fail --silent --show-error --location --retry 5 "$release" -o "$plugin"
checksum=a91e930a076b91e6c69f11d1dbe3c06729ae765fb9dbb3f97cb808e784647399
printf '%s  %s\n' "$checksum" "$plugin" | sha256sum --check --status
chmod 0755 "$plugin"

# EBS Nitro xuất hiện sau lúc EC2 khởi động. Ghép theo serial của đúng volume.
device=
for i in {1..90}; do
    device=$(lsblk -d -n -o PATH,SERIAL | awk -v serial="$VOLUME_SERIAL" '$2 == serial {print $1}')
    [[ -n "$device" ]] && break
    sleep 2
done
[[ -b "$device" ]] || { echo "Staging data volume is missing"; exit 1; }
if ! blkid -s TYPE -o value "$device" | grep -q .; then
    [[ "$(lsblk -nr -o TYPE "$device")" == disk ]] || { echo "Unexpected data partition layout"; exit 1; }
    [[ -z "$(wipefs --noheadings --output TYPE "$device")" ]] || { echo "Unexpected data volume signature"; exit 1; }
    mkfs.ext4 "$device"
fi
[[ "$(blkid -s TYPE -o value "$device")" == ext4 ]] || { echo "Unexpected data filesystem"; exit 1; }
uuid=$(blkid -s UUID -o value "$device")
grep -q ' /srv/delivery-data ' /etc/fstab || printf 'UUID=%s /srv/delivery-data ext4 defaults 0 2\n' "$uuid" >> /etc/fstab
mountpoint -q /srv/delivery-data || mount /srv/delivery-data
install -d /srv/delivery-data/postgres

# Docker chỉ khởi động sau khi volume dữ liệu đã được mount.
printf '[Unit]\nRequiresMountsFor=/srv/delivery-data\n' > /etc/systemd/system/docker.service.d/delivery-storage.conf
systemctl daemon-reload
systemctl enable --now docker amazon-ssm-agent
touch /opt/delivery-w7/bootstrap-ready
