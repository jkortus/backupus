#!/bin/bash -x

MACHINE="test"

function cleanup {
    podman machine stop "$MACHINE" 2>/dev/null
    podman machine rm -f "$MACHINE" 2>/dev/null
}

cleanup
podman machine init --disk-size 20  --cpus 2 --memory 2048 --volume "/home/jk/wrx/src/backupus:/var/home/core/backupus:ro"  "$MACHINE"
podman machine start --no-info "$MACHINE"
#podman machine cp ../ "$MACHINE:~/backupus"
podman machine ssh test "echo export SAFE_TO_RUN_TESTS=1 >> ~/.bashrc"

#echo "RETURN CODE: $?"



#cleanup




