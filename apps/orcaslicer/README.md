# OrcaSlicer desktop (openprinthq-orcaslicer)

OrcaSlicer in the browser for OpenPrintHQ: [linuxserver.io's OrcaSlicer image](https://github.com/linuxserver/docker-orcaslicer)
(OrcaSlicer in a Selkies 2 web desktop), restyled to look like the rest of OpenPrintHQ, and able to open files the
farm sends it (B49). OrcaSlicer keeps every control, layout, icon and word. Only colours and fonts change, and
only where they are read from files at run time; OrcaSlicer's source is not changed or rebuilt.

While `upstream.env` names a fork's release (the `ORCA_FORK_*` lines, now James's norjms/OrcaSlicer for the Bambu Lab
H3C fixes), OrcaSlicer itself comes from that release's AppImage for each architecture, with the Linux Open Bamboo
network plug-in that `custom-cont-init.d/50-obn-plugins` installs into each person's OrcaSlicer at start-up. The
image is then tagged with the fork's version and linuxserver.io's build number, such as `2.6.0-ls59`.

Since `v2.5.4-ls59` linuxserver.io builds the image on Selkies 2: one compiled server (`/usr/bin/selkies`) with its
web client inside it, its own window manager (no labwc or openbox), its own session bus, and no nginx. The
conversion below is written for that base.

What is the hub's alone stays out of that fork and lives here and in norjms/openprinthq: the OpenPrintHQ tab
(the add-on `ahi-farm-connect` installs, from `farm/control-plane/orcaslicer-addon` at the commit the Dockerfile
names), the Open Bamboo start-up step (`fork/custom-cont-init.d`), the restyle and the farm connection. The fork
carries only OrcaSlicer changes meant for upstream (the H3C pull request branches and the like), so the hub
takes them from its release without the fork carrying any hub code.

This folder holds no copy of the upstream image. It holds the steps that restyle a published
linuxserver.io release, and the build applies them to the release named in `upstream.env`:

| File | What it is |
|---|---|
| `upstream.env` | The upstream image built from: its version tag, the digest that tag must be, and the linuxserver/docker-orcaslicer commit it was built from. Also the fontsource version for the web fonts. |
| `convert/convert.py` | The restyle, as a script. Each edit names the exact text it changes and stops the build if a release no longer has it. |
| `convert/files/` | Files added to the image: the page stylesheet, the GTK theme and settings, the start-up steps (OrcaSlicer's dark mode for a new `/config`, Files, the page's manifest, the browser, the farm), the farm inbox watcher and OrcaSlicer's launcher (`ahi-orca`). |
| `Dockerfile` | Takes the pinned image, adds the fonts, runs the conversion. |
| `tests/` | `run.sh` takes every file the conversion edits out of the pinned image and tests the conversion on them (they fail if the image lacks one); with `IMAGE=` set it also checks a built image. Needs Docker (`DOCKER="sudo docker"` where the user is not in the docker group) and Python 3. |

## What changes

| Where | Before | After |
|---|---|---|
| Web desktop page (Selkies web client) | Selkies' pink and violet toolbar, Inter, light and dark modes | A copy of Selkies' on-disk client (`/usr/share/selkies/web`), `artisanhub-dashboard`, which the image serves with `SELKIES_WEB_ROOT`: openprinthq-ui colours (accent `#8fd3ff`, page `#172028`) on the toolbar, its menus, dialogs and the Files panel, a glass toolbar with a 28px radius, Manrope with Sora for the wordmark, dark only (the light-mode switch is hidden). Without `SELKIES_WEB_ROOT` Selkies serves its own client from inside its binary. |
| Page install colours (manifest) | `#000000` | `#172028` (`init-ahi-dashboard`) |
| Window title bar (Selkies' window manager) | Light or dark, as the browser asks | Dark (`SELKIES_COLOR_SCHEME=dark`). Selkies' window manager reads no theme files, so it keeps Selkies' own dark colours; OrcaSlicer's main window, alone on the desktop, has no title bar of the window manager's. |
| OrcaSlicer's native controls (GTK 3) | Adwaita, light | Theme `OpenPrintHQ`: Adwaita dark under the openprinthq-ui colours, Manrope 10 (`/etc/gtk-3.0/settings.ini`) |
| OrcaSlicer's dark mode | Off | On for a new `/config` (an existing `OrcaSlicer.conf` is never changed) |
| OrcaSlicer's web pages (home, setup wizard, dialogs) | Orca's dark values (`#2d2d31`, `#009688` ...) | The canvas's colour map: panel `#273642`, sidebar `rgba(255,255,255,0.08)` on `#172028`, accent `#8fd3ff` with dark text on it, text `#f1f6fa`, muted `rgba(236,243,248,0.75)`, field `rgba(20,30,38,0.5)` with a 0.2 white line, error `#e66767`; font Manrope |
| Files (`FILE_MANAGER_PATH`, `/config/Files` as OpenPrintHQ sets it) | Uploads and downloads in `~/Desktop` | At each start: `Files` and `Files/Exports` exist and belong to the desktop's user, as does a `Send to hub` folder mounted there (never its contents); OrcaSlicer's file dialogs get bookmarks for Files, Library, Exports, Send to hub and Shared when present, ahead of the person's own (which are kept); OrcaSlicer exports to `Exports` and opens from `Files` until the person picks somewhere else (only keys not yet set are added) |
| Bambu Lab printers (fork build) | OrcaSlicer 2.6 offers only Orca Cloud on a new `/config` (its `cloud_providers` gets `bbl` only when the network plug-in was there before its first start), and Open Bamboo keeps the cloud closed (`block_cloud = 1`). Behind the installer's egress router OrcaSlicer cannot reach printers on the local network, so it saw no Bambu Lab printer at all | `ahi-bambu-cloud`, run by `50-obn-plugins` at each start, adds `bbl` to `cloud_providers` once per person, so the Bambu Cloud sign-in shows on the home page (a person who turns it off in Preferences keeps it off). When the person's OrcaSlicer folder holds Bambu's `slicer_cert.pem` and `slicer_key.pem` (never in the image), it also sets `block_cloud = 0` and `client_name = BambuStudio` in `obn.conf` once, so signed commands reach printers through Bambu's cloud MQTT with Developer Mode off |
| Opening files from the farm | None | The installer mounts the desktop's inbox at `Files/From the farm`. The farm's "Open in OrcaSlicer" writes the file there and a marker `.open-<name>`; `svc-ahi-inbox` opens each marked file in the OrcaSlicer already running (or starts one when none has run for a minute), once. For that, OrcaSlicer's "single instance" is turned on at every start; Selkies runs the session's bus, and `svc-ahi-inbox` starts OrcaSlicer with the session's environment (`selkies-session-env.json` in the runtime folder, read by `ahi_session_env.py`) so it finds the running one. `From the farm` gets a bookmark too. |
| Web addresses (sign-in pages, help links) | `HARDEN_DESKTOP` takes `xdg-open` away, so OrcaSlicer's "open in browser" does nothing and its sign-ins (Orca Cloud, SimplyPrint, 3DPrinterOS, and the Google and other social accounts they offer) cannot start | `ahi-open-url` opens http and https addresses, and nothing else, in upstream's Firefox. It is `xdg-open`, `$BROWSER` (in the image's environment, which Selkies starts the session with) and the default handler for web addresses (`/etc/xdg/mimeapps.list`), so the sign-in page opens in the desktop and its `http://localhost` answer reaches OrcaSlicer. Firefox runs with policies: no `file://` pages, no developer tools or `about:config`, no saved passwords (a desktop can be shared), downloads to `Files`. It starts through `ahi-firefox`, which shares the person's sign-ins with their other desktops when the installer mounts a sign-ins folder at `/ahi-browser` (OPHQ-163, `ahi_signins.py`, the same as the other desktops' `common/files/browser/ahi_signins.py`). |

### Left out: needs OrcaSlicer source changes

These are drawn by OrcaSlicer's C++ code with colours compiled into it, so they keep OrcaSlicer's own dark
colours here. They belong to the OrcaSlicer fork's recolour (retheme Task 10 (b)), which replaces the dark
colour table from openprinthq-ui's generated C++ header:

- The dark colour table of OrcaSlicer's own widgets (`StateColor` dark map): tab bar, sidebar, buttons,
  combo boxes, switches, the parameter pages and their accent green.
- The 3D plate view: background, bed, grid, selection and gizmo colours (`GLCanvas3D` and the 3D scene).
- Colours injected at run time into the dialog pages (`--orca-*` from `WebViewHostDialog`).
- Warning and error colours in OrcaSlicer's notifications (ImGui), and the G-code viewer's legend colours.
- Fonts of the ImGui overlays (they load OrcaSlicer's bundled fonts) and the G-code viewer, which would take
  JetBrains Mono.
- Icons: unchanged by design (visuals keep OrcaSlicer's icons).

Also seen, and left as upstream shows it:

- OrcaSlicer draws its own title row (menu, undo, Calibration, window buttons). On Selkies 2 its main window is
  alone on the desktop, maximised and without the window manager's title bar; dialogs such as the setup wizard
  open in their own size with the window manager's dark title bar.
- The light values of the wizard's per-page sheets (`guide/<n>/*.css`) are unchanged; they only show when
  OrcaSlicer's dark mode is off.
- The Selkies logo in the toolbar keeps its own colours (icons are not changed).

## Keeping up with upstream

This happens on its own:

- **`orcaslicer-upstream.yml`**, every day and on demand: when linuxserver.io has a newer `vX.Y.Z-lsN` release than
  `upstream.env` names (a new OrcaSlicer release, or a new build of the same one; never older, never a
  prerelease, `latest` or a branch), it moves `upstream.env` and the `Dockerfile` defaults to it, with the
  digest the tag is now and the commit it was built from, runs the tests, commits to `main` and publishes.
- **`orcaslicer-publish.yml`**, on every change to `main` that changes the image, and on demand: tests, builds both
  architectures, pushes the image, checks the pushed image, makes sure the farm's slicing service is
  published at the same OrcaSlicer version (building it from `farm/slicer` in `norjms/openprinthq` with OrcaSlicer's
  own checksums when it is not), and makes a release whose `orcaslicer.json` names both images by digest.
- OpenPrintHQ installations read the latest release's `orcaslicer.json` and offer the new version to their
  people; nothing changes on an installation until someone accepts it there.

By hand, the same steps: read the tag's digest with `docker buildx imagetools inspect
lscr.io/linuxserver/orcaslicer:vX.Y.Z-lsN` and its commit with `git ls-remote
https://github.com/linuxserver/docker-orcaslicer vX.Y.Z-lsN`; move the three image lines and `UPSTREAM_COMMIT` in
`upstream.env` and the two `ARG` defaults in the `Dockerfile` (a test checks they agree); run `tests/run.sh`.

## Building

From the repository root. linuxserver.io publishes this image for amd64 and arm64 (the `v2.5.4-ls59` index pinned in `upstream.env` carries
both), so it is built for both. The build reads its arguments from `upstream.env`:

```sh
. apps/orcaslicer/upstream.env
docker buildx build -f apps/orcaslicer/Dockerfile --platform linux/amd64,linux/arm64 \
  --build-arg ORCASLICER_IMAGE="$ORCASLICER_IMAGE" \
  --build-arg ORCASLICER_VERSION="$ORCASLICER_VERSION" \
  --build-arg ORCASLICER_DIGEST="$ORCASLICER_DIGEST" \
  --build-arg FONTSOURCE_VERSION="$FONTSOURCE_VERSION" \
  -t openprinthq-orcaslicer:local .
IMAGE=openprinthq-orcaslicer:local apps/orcaslicer/tests/run.sh
```

Published images are `ghcr.io/norjms/openprinthq-orcaslicer`. `orcaslicer-publish.yml` tags each one
`sha-<commit>`, `latest`, the OrcaSlicer version in the image and that version with linuxserver.io's build number.
Without the `ORCA_FORK_*` lines that is the upstream version from `upstream.env` (`2.5.4-ls59` and `2.5.4`); while
they are set it is the fork's version (`2.6.0-ls59` and `2.6.0`), the same tags `build/release.sh` gives the release
build. With a fork, the farm's slicing service at that version must already be published (from `farm/slicer` in
norjms/openprinthq), because there is no OrcaSlicer release for the workflow to build it from. Installs pin an image
by tag and digest.

## How the installer serves it

At `/apps/orcaslicer/` of the hub's name, behind Authelia, like the farm (the installer's `components.py`,
`caddy.py` and `authelia.py`). The image is pinned by tag and digest
(`ghcr.io/norjms/openprinthq-orcaslicer:2.6.0-ls59@sha256:<digest>`). The container is not published on any
port: it sits on an internal network of its own, which only Caddy joins besides it, and reaches the internet
only through its router (`orcaslicer-egress`). With a desktop for each person, Caddy sends the path to that
person's own desktop by the login Authelia answers with.

Its environment:

```yaml
PUID: "1000"
PGID: "1000"
TZ: Etc/UTC
SUBFOLDER: /apps/orcaslicer/       # Selkies serves its page, its websocket and /api/health under this path
TITLE: OrcaSlicer
DASHBOARD: artisanhub-dashboard    # older images' page switch; the image itself sets SELKIES_WEB_ROOT
HARDEN_DESKTOP: "true"             # no terminal, no sudo, no xdg-open; the desktop is reachable from the web
NO_GAMEPAD: "true"
NO_WEBCAM: "true"
SELKIES_MODE: websockets           # picture and input over the websocket the proxy forwards, no WebRTC
SELKIES_ENABLE_DUAL_MODE: "false"
FILE_MANAGER_PATH: /config/Files
```

with OrcaSlicer's settings and projects on a `/config` volume, the hub's library read-only at `Files/Library`,
`Files/Send to hub` and `Files/From the farm` as above, and 1 GB of shared memory.

Port 3000 is Selkies' plain HTTP port, meant to sit behind a proxy; Caddy gives the browser the secure context
Selkies needs. Authelia's rule for `^/apps/orcaslicer([/?].*)?$` on the hub's name (`one_factor`) lets in the
`hub-admins` and `openprinthq-owners` groups and `orcaslicer-users`, the group the hub's owner gives the desktop
to on People.

The hub's Slicing pages link to `/apps/orcaslicer/`.

## Running it by hand

```sh
docker run -d --name orcaslicer -p 127.0.0.1:3000:3000 -e PUID=1000 -e PGID=1000 \
  --shm-size=1g -v orcaslicer-config:/config ghcr.io/norjms/openprinthq-orcaslicer:latest
```

Open `http://localhost:3000/`. Everything linuxserver.io documents for its image applies
([configuration reference](https://docs.linuxserver.io/selkies/user-guide/configuration/)).

## Licence

linuxserver.io's files are under the GNU General Public License, version 3, and so are this repository's own
files: see `LICENSE`. OrcaSlicer, in the image, is under the GNU Affero General Public License, version 3
(`LICENSES/AGPL-3.0.txt`), including its web resource files as `convert/convert.py` changes them. `NOTICE`
lists every work in the image and its licence.
