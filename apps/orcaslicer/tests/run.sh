#!/usr/bin/env bash
# Run the tests: take the converted files out of the pinned upstream image, test the conversion on them, and,
# with IMAGE set, check a built image has every change in place.
#
#   tests/run.sh                                  conversion tests
#   IMAGE=openprinthq-orcaslicer:local tests/run.sh   and the built image
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
docker="${DOCKER:-docker}"

DOCKER="$docker" bash "$here/tests/extract-upstream.sh"
python3 -m unittest discover -s "$here/tests" -v

if [ -n "${IMAGE:-}" ]; then
  echo "checking $IMAGE"
  $docker run --rm --entrypoint /bin/bash "$IMAGE" -c '
    set -e
    test "$SELKIES_WEB_ROOT" = /usr/share/selkies/artisanhub-dashboard
    test "$SELKIES_COLOR_SCHEME" = dark
    d=$SELKIES_WEB_ROOT
    grep -q "ahi/ahi-dashboard.css" $d/index.html
    test -x /etc/s6-overlay/s6-rc.d/init-ahi-dashboard/run
    for f in manrope-latin-400-normal manrope-latin-600-normal sora-latin-500-normal jetbrains-mono-latin-400-normal; do
      test -s $d/ahi/fonts/$f.woff2
    done
    test -s /usr/share/themes/ArtisanHub/gtk-3.0/gtk.css
    grep -q "gtk-theme-name=ArtisanHub" /etc/gtk-3.0/settings.ini
    fc-list | grep -qi manrope
    fc-list | grep -qi "jetbrains mono"
    test -x /etc/s6-overlay/s6-rc.d/init-ahi-orca/run
    test -x /etc/s6-overlay/s6-rc.d/init-ahi-files/run
    test -x /etc/s6-overlay/s6-rc.d/svc-ahi-inbox/run
    test -e /etc/s6-overlay/s6-rc.d/svc-ahi-inbox/dependencies.d/svc-selkies
    test -x /usr/local/lib/ahi/ahi_session_env.py
    # The egress rules the installer sets (router and desktop) need nftables in the image.
    command -v nft > /dev/null
    grep -q "#8fd3ff" /opt/orcaslicer/resources/web/include/global.css
    test -s /usr/share/doc/openprinthq-orcaslicer/NOTICE
    test -x /usr/local/bin/ahi-open-url
    test -x /usr/local/bin/xdg-open
    test "$BROWSER" = /usr/local/bin/ahi-open-url
    grep -q "x-scheme-handler/https=ahi-browser.desktop" /etc/xdg/mimeapps.list
    grep -q "file:///" /usr/lib/firefox/distribution/policies.json
    test -x /etc/s6-overlay/s6-rc.d/init-ahi-browser/run
    if /usr/local/bin/ahi-open-url file:///etc/passwd 2> /dev/null; then echo "the opener opened a file" >&2; exit 1; fi
    # Firefox shares sign-ins across desktops (OPHQ-163): the opener and the menu use the wrapper.
    test -x /usr/local/bin/ahi-firefox
    grep -q "^exec /usr/local/bin/ahi-firefox " /usr/local/bin/ahi-open-url
    if grep -qs "<command>/usr/bin/firefox</command>" /defaults/menu.xml /defaults/menu_wayland.xml; then
      echo "a menu still starts Firefox without the shared sign-ins" >&2; exit 1
    fi
    test -x /usr/local/bin/ahi-farm-connect
    test -x /etc/s6-overlay/s6-rc.d/init-ahi-farm/run
    grep -q "^VERSION = " /opt/ahi/addon/openprinthq_print_queue.py
    grep -q "OPENPRINTHQ_API_KEY" /opt/ahi/addon/openprinthq_print_queue.py
    # The fork build offers Bambu Cloud and opens the Open Bamboo cloud link: ahi-bambu-cloud, run by 50-obn-plugins.
    if [ -d /opt/obn ]; then
      test -x /usr/local/bin/ahi-bambu-cloud
      grep -q "ahi-bambu-cloud" /custom-cont-init.d/50-obn-plugins
    fi
    echo "image: every change in place"
  '
fi
