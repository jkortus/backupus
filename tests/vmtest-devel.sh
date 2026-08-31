#!/bin/bash
cd "$(dirname "$0")"

MACHINE="backupus_test"

function cleanup {
    podman machine stop "$MACHINE" 2>/dev/null
    podman machine rm -f "$MACHINE" 2>/dev/null
}

cleanup
podman machine init --disk-size 20  --cpus 2 --memory 2048 --volume "$(realpath ..):/var/home/core/backupus:ro"  "$MACHINE"
podman machine start --no-info "$MACHINE"
podman machine ssh $MACHINE "echo export SAFE_TO_RUN_TESTS=1 >> ~/.bashrc"
echo "*********************************************************************"
echo "Enter the machine using: podman machine ssh $MACHINE"
echo "Devel files are in /home/core"
echo "To do wild stuff in the filesystem use: ostree admin unlock --hotfix"
echo "Gain root via sudo bash"
echo "*********************************************************************"




