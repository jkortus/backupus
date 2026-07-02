#!/bin/bash

if [[ -z "$SAFE_TO_RUN_TESTS" ]]; then
    echo "Assuming it is not safe to run tests, export SAFE_TO_RUN_TESTS variable to indicate it is safe. Aborting." >&2
    exit 1
fi

function report_failure {
    echo >&2
    echo "***********************************" >&2
    echo "** ERROR - test case has FAILED! **" >&2
    echo "***********************************" >&2
    if [[ ! -z "$1" ]]; then
        echo "Supplied info: $1" >&2
    fi
    echo >&2
    exit 1
}


cd "$(dirname "$0")"
if [[ ! -z "$1" ]]; then
    echo "~~~~~~~~~~~ Case (manual pick): $1 ~~~~~~~~~~~"
    cases/$1/run || report_failure "$1"
    echo "$1 FINISHED SUCCESSFULLY"
    echo
    echo
else
    for casedir in `find cases -maxdepth 1 -type d | tail -n +2 | sort`; do
        echo "~~~~~~~~~~~ Case $casedir ~~~~~~~~~~~"
        $casedir/run || report_failure "$casedir"
        echo
        echo
    done
    echo
    echo "**************************************"
    echo "** ALL TESTS FINISHED SUCCESSFULLY. **"
    echo "**************************************"
    echo
fi
