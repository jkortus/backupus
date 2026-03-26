#!/bin/bash

if [[ -z "$SAFE_TO_RUN_TESTS" ]]; then
    echo "Assuming it is not safe to run tests, export SAFE_TO_RUN_TESTS variable to indicate it is safe. Aborting." >&2
    exit 1
fi

function report_failure {
    echo "ERROR - test case has FAILED!"
    exit 1
}


cd "$(dirname "$0")"
if [[ ! -z "$1" ]]; then
    echo "~~~~~~~~~~~ Case (manual pick): $1 ~~~~~~~~~~~"
    cases/$1/run || report_failure
    echo "$1 FINISHED SUCCESSFULLY"
    echo
    echo
else
    for casedir in `find cases -type d -maxdepth 1| tail -n +2`; do
        echo "~~~~~~~~~~~ Case $casedir ~~~~~~~~~~~"
        $casedir/run || report_failure
        echo
        echo
    done
    echo "ALL TESTS FINISHED SUCCESSFULLY."
fi
