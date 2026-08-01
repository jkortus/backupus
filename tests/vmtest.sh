#!/bin/bash

if [[ ! -z "$TEST_DEBUG" ]]; then
    set -x
fi
MACHINE="backupus_test"

function cleanup {
    podman machine stop "$MACHINE" 2>/dev/null
    podman machine rm -f "$MACHINE" 2>/dev/null
}

function podman_init {
    cleanup
    podman machine init --disk-size 20  --cpus 2 --memory 2048 --volume ""  "$MACHINE"
    podman machine start --no-info "$MACHINE"
    # avoid random time jumps due to ntp syncs
    podman machine ssh $MACHINE "sudo systemctl disable --now chronyd.service"
    podman machine cp "$(dirname $0)/../" "$MACHINE:~/backupus"
    podman machine ssh $MACHINE "echo export SAFE_TO_RUN_TESTS=1 >> ~/.bashrc"
}
# normal run
podman_init
podman machine ssh $MACHINE "sudo -E ~/backupus/tests/run-tests.sh"
TEST_EXIT_CODE=$?
echo "NORMAL RUN RETURN CODE: $TEST_EXIT_CODE"
cleanup
# abort now if tests failed
if ! [[ $TEST_EXIT_CODE -eq 0 ]]; then
    exit $TEST_EXIT_CODE
fi

# debug run, to verify also the debug code paths
podman_init
podman machine ssh $MACHINE "TEST_DEBUG=1 sudo -E ~/backupus/tests/run-tests.sh"
TEST_EXIT_CODE=$?
echo "DEBUG RUN RETURN CODE: $TEST_EXIT_CODE"
cleanup

exit $TEST_EXIT_CODE





