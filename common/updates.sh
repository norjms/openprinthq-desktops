#!/bin/sh
# The first step on linuxserver.io's image: the system's updates since that image was built, and the parts of it that no
# desktop here uses, taken out with their own weaknesses. Nothing here replaces a file convert.py edits.
#
# The Dockerfiles' OS_UPDATES is a date. Changing it is what makes a build run this again and take newer updates, when the
# release pipeline's scan for known vulnerabilities says there is a reason.
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get -y -o Dpkg::Options::=--force-confold upgrade
# A whole Docker engine, for running containers inside the desktop, and USB printers for paper. A Dockerfile names more
# (python3-setuptools, which only builds Python packages) when its next step does not need them.
unused=""
for package in docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin docker-ce-rootless-extras \
  ipp-usb "$@"; do
  if dpkg-query -W -f '${Status}' "$package" 2>/dev/null | grep -q '^install ok installed'; then unused="$unused $package"; fi
done
# shellcheck disable=SC2086
[ -z "$unused" ] || apt-get -y purge $unused
rm -f /usr/bin/pebble
# Selkies runs from its own Python; pip only put it there.
if [ -x /lsiopy/bin/python3 ]; then /lsiopy/bin/python3 -m pip uninstall -y -q --root-user-action=ignore pip || true; fi
apt-get clean
rm -rf /var/lib/apt/lists/* /var/tmp/*
