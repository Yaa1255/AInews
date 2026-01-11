#!/bin/sh
set -eu

export TZ="${TZ:-Asia/Tokyo}"

echo "[scheduler] TZ=$TZ"
echo "[scheduler] crontab:"
cat /etc/crontabs/root || true

mkdir -p /var/log
touch /var/log/cron.log

# 前台运行，容器不退出
crond -f -l 2
