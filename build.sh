#!/bin/bash


function build-rpms {
    if [[ $1 != "" ]]; then
        suffix=".$1"
    else
        suffix=""
    fi
    python tests.py && \
    ./tests/vmtest.sh && \
    rpmbuild -ba backupus.spec \
        --define "_sourcedir $(pwd)" \
        --define "_rpmdir $(pwd)/RPMS" \
        --define "_srcrpmdir $(pwd)/SRPMS" \
        --define "_builddir /tmp/build" \
        --define "dist $(date +%Y%m%d.%H%M).$(git rev-parse --short HEAD)${suffix}" && \

    rpm --addsign RPMS/noarch/*.rpm && \
    rpm --addsign SRPMS/*.rpm
}

if [[ $1 == "release" ]]; then
    # release build, build with latest git commited code
    echo "Release build"
    rm -rf RPMS SRPMS 2>/dev/null
    curdir=$(pwd)
    tempdir=$(mktemp -d)
    git clone . "$tempdir"
    cd "$tempdir"
    build-rpms
    mv RPMS "$curdir"
    mv SRPMS "$curdir"
    rm -rf "$tempdir"
else
# dev build, build with current code
    echo "Development build"
    rm -rf RPMS SRPMS 2>/dev/null
    build-rpms devel
fi
