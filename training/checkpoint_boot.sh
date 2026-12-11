#!/bin/sh
set -eu

mode=$(cat /sys/class/dmi/id/product_serial)
case "$mode" in
    robot-training-start) set -- ;;
    robot-training-resume) set -- --resume ;;
    *) exit 0 ;;
esac

port=/dev/virtio-ports/org.robot.training
test -c "$port"
exec > "$port" 2>&1
trap 'status=$?; printf "ROBOT_TRAINING_PROCESS_EXIT=%s\n" "$status"; systemctl poweroff --no-block' EXIT

udevadm settle --timeout=30
mountpoint=/mnt/robot-cpu
install -d "$mountpoint"
mount -o ro /dev/disk/by-label/ROBOTCPU "$mountpoint"
interval=$(cat /etc/robot-training-checkpoint-interval)
sh "$mountpoint/benchmark_lora.sh" "$mountpoint" --checkpoint-every "$interval" "$@"
