#!/bin/bash
rm -rf RPMS SRPMS 2>/dev/null
python tests.py && \
rpmbuild -ba backupus.spec \
    --define "_sourcedir $(pwd)" \
    --define "_rpmdir $(pwd)/RPMS" \
    --define "_srcrpmdir $(pwd)/SRPMS" \
    --define "_builddir /tmp/build" \
    --define "dist $(date +%Y%m%d.%H%M).$(git rev-parse --short HEAD)" && \

rpm --addsign RPMS/noarch/*.rpm
rpm --addsign SRPMS/*.rpm

