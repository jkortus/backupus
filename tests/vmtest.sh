#!/bin/bash

if [[ ! -z "$TEST_DEBUG" ]]; then
    set -x
fi
MACHINE="backupus_test"

function cleanup {
    podman machine stop "$MACHINE" 2>/dev/null
    podman machine rm -f "$MACHINE" 2>/dev/null
}

cleanup
podman machine init --disk-size 20  --cpus 2 --memory 2048 --volume ""  "$MACHINE"
podman machine start --no-info "$MACHINE"
podman machine cp "$(dirname $0)/../" "$MACHINE:~/backupus"
podman machine ssh $MACHINE "echo export SAFE_TO_RUN_TESTS=1 >> ~/.bashrc"
podman machine ssh $MACHINE "sudo -E ~/backupus/tests/run-tests.sh"
echo "RETURN CODE: $?"
podman machine rm -f "$MACHINE"


#cleanup




