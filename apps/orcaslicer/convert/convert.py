#!/usr/bin/env python3
"""Restyle linuxserver.io's OrcaSlicer image for OpenPrintHQ, and let the farm open files in it.

    python3 convert/convert.py [root]

Runs inside the image build (root "/"), or on a copy of the image's files for the tests. OrcaSlicer keeps
every control, layout, icon and word; only colours and fonts change, and only where they are read from files
at run time, with no change to OrcaSlicer's source:

1. The web desktop's page. Selkies 2 serves its own web client from its binary unless SELKIES_WEB_ROOT names a
   folder; the on-disk copy of that client (usr/share/selkies/web) is copied to "artisanhub-dashboard", which
   the image names in SELKIES_WEB_ROOT. The copy loads ahi-dashboard.css after Selkies' own stylesheets:
   Manrope and Sora, the openprinthq-ui colours on the toolbar, its menus, dialogs and file panel, glass
   panels, and no light-mode switch (OpenPrintHQ is dark only). init-ahi-dashboard writes the page's install
   manifest at each start, in the page colour.
2. The window manager. Selkies 2 manages the windows itself (no labwc) and draws its title bars in the
   desktop's light or dark scheme; the image locks the scheme dark (SELKIES_COLOR_SCHEME). Selkies' window
   manager reads no theme files, so the title bar keeps Selkies' own dark colours.
3. GTK. OrcaSlicer's Linux build is wxWidgets on GTK 3, which takes native controls (text fields, lists,
   menus, dialogs, scroll bars, tooltips) from the GTK theme. The default is Adwaita, light. A theme
   "ArtisanHub" is added (Adwaita dark under the openprinthq-ui colours) and set with Manrope as the font in
   /etc/gtk-3.0/settings.ini.
4. OrcaSlicer's own dark mode. Turned on for a new /config (an existing OrcaSlicer.conf is never changed), and
   its colours that live in files are mapped per the OrcaSlicer canvas's colour map: the dark values of the
   web pages' shared colour sheet (home page, setup wizard, dialogs) and the setup wizard's dark sheet, with
   Manrope as the pages' font.

5. Opening files sent from the farm (B49). The installer mounts each desktop's inbox at "From the farm" in
   Files; svc-ahi-inbox opens what arrives there in the OrcaSlicer already running. That needs OrcaSlicer's
   "single instance" on and a session bus to find the running window by: Selkies 2 runs the session's bus
   itself and writes the session's environment to selkies-session-env.json in the runtime folder, which
   svc-ahi-inbox starts OrcaSlicer with; init-ahi-orca turns the setting on.

6. Printing to the hub's print queue (Q9). The farm leaves a connection in the inbox; ahi-farm-connect installs
   the OrcaSlicer add-on (OpenPrintHQ Print Queue, AGPL-3.0, put in /opt/ahi/addon by the Dockerfile), gives it
   the farm's address and key, and adds one printer per farm printer. init-ahi-farm runs it before OrcaSlicer
   starts, svc-ahi-inbox when OrcaSlicer closes (and opens it again).

Every edit names text that must be found a set number of times. When an upstream release changes that text,
or a file the script edits is missing, the script stops and says which, rather than guessing; fix the anchor
here and run it again.
"""

from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = HERE / "files"

# Selkies 2's web client as it is on disk (the binary serves the same files from inside itself), and the copy the
# image serves instead (SELKIES_WEB_ROOT in the Dockerfile).
DASHBOARD_SRC = "usr/share/selkies/web"
DASHBOARD = "usr/share/selkies/artisanhub-dashboard"
ORCA_WEB = "opt/orcaslicer/resources/web"
GLOBAL_CSS = f"{ORCA_WEB}/include/global.css"
GUIDE_DARK = f"{ORCA_WEB}/guide/css/dark.css"
FONT_FILES = (f"{ORCA_WEB}/guide/css/common.css", f"{ORCA_WEB}/homepage/css/home.css",
              f"{ORCA_WEB}/dialog/css/common.css")
GTK_SETTINGS = "etc/gtk-3.0/settings.ini"
S6 = "etc/s6-overlay/s6-rc.d"
# The browser OrcaSlicer opens sign-in pages and links in (Q8): upstream's Firefox, our opener in front of it.
FIREFOX_INI = "usr/lib/firefox/application.ini"
FIREFOX_POLICIES = "usr/lib/firefox/distribution/policies.json"
OPENER = "usr/local/bin/ahi-open-url"
XDG_OPEN = "usr/local/bin/xdg-open"
# Firefox with the web sign-ins every desktop shares (OPHQ-163), and the script that merges them.
FIREFOX = "usr/local/bin/ahi-firefox"
SIGNINS = "usr/local/lib/ahi/ahi_signins.py"
# The desktop's own menus, whose Firefox item becomes ahi-firefox when they have one.
MENUS = ("defaults/menu.xml", "defaults/menu_wayland.xml")
BROWSER_DESKTOP = "usr/share/applications/ahi-browser.desktop"
MIMEAPPS = "etc/xdg/mimeapps.list"
# Q9: prints from OrcaSlicer go to the hub's print queue, through the OrcaSlicer add-on (the Dockerfile puts it in
# /opt/ahi/addon); ahi-farm-connect takes the farm's connection (init-ahi-farm, svc-ahi-inbox).
FARM_CONNECT = "usr/local/bin/ahi-farm-connect"
# B49: what svc-ahi-inbox reads the Selkies session's environment with.
SESSION_ENV = "usr/local/lib/ahi/ahi_session_env.py"
# Q9: OrcaSlicer's launcher, with the farm's address and key; the desktop's autostart starts OrcaSlicer through it.
ORCA_LAUNCHER = "usr/local/bin/ahi-orca"
AUTOSTARTS = ("defaults/autostart", "defaults/autostart_wayland")

# Every upstream file the conversion reads or edits. The tests take exactly these out of the pinned image.
EDITED = (f"{DASHBOARD_SRC}/index.html", GLOBAL_CSS, GUIDE_DARK, FIREFOX_INI) + FONT_FILES + AUTOSTARTS
# Upstream folders the conversion adds to; they must exist.
FOLDERS = (DASHBOARD_SRC, f"{DASHBOARD_SRC}/assets", "etc/gtk-3.0", "usr/share/themes", f"{S6}/init-config",
           f"{S6}/init-config-end/dependencies.d", f"{S6}/user/contents.d", f"{S6}/svc-selkies/dependencies.d",
           f"{S6}/init-selkies-config", "usr/share/applications", "etc/xdg")

# openprinthq-ui v0.1.0 values (dist/theme.css), and the solid colours they make over the page where a
# native toolkit cannot blend (GTK paints opaque colours).
PAGE = "#172028"         # --ah-page
PAGE_MID = "#273642"     # --ah-page-mid: window and panel background, per the canvas's colour map
SOLID_PANEL = "#26343f"  # --ah-solid-panel
TEXT = "#f1f6fa"         # --ah-text
ACCENT = "#8fd3ff"       # --ah-accent
ON_ACCENT = "#1d2a34"    # --ah-on-accent
LINK = "#bfe6ff"         # --ah-link
ATTENTION = "#ffb38a"    # --ah-attention
FAILURE = "#e66767"      # --ah-failure
SIDEBAR = "#2a3239"      # --ah-glass (white 0.08) over the page: sidebar and tab bar
FIELD = "#1e2a34"        # --ah-field (rgba(20,30,38,0.5)) over the panel background
FIELD_LINE = "#525e68"   # --ah-field-line (white 0.2) over the panel background
ROW_LINE = "#384651"     # --ah-row-line (white 0.08) over the panel background
HOVER = "#3d4a55"        # --ah-track (white 0.1) over the panel background, a step up from the panel
MUTED = "#bbc4cb"        # --ah-text-3-large (0.75) over the panel background
TEXT_2 = "#cfd7dd"       # --ah-text-2 (0.85) over the panel background
DISABLED = "#7d8890"     # white 0.4 over the panel background, for disabled text only

# The dark block of OrcaSlicer's shared web colour sheet, mapped per the canvas: background, sidebar, accent,
# text, muted text, input field, warning and error.
GLOBAL_DARK = {
    "--main-color": ACCENT,
    "--main-color-hover": LINK,
    "--main-color-fixed": ACCENT,
    "--bg-color": PAGE_MID,
    "--bg-color-secondary": SOLID_PANEL,
    "--bg-color-alt": PAGE,
    "--bg-color-sidebar": SIDEBAR,
    "--fg-color-text": TEXT,
    "--fg-color-label": TEXT_2,
    "--fg-color-disabled": DISABLED,
    "--focus-bg-item": "#2f4b5f",   # accent at 0.16 over the panel background
    "--focus-bg-box": "#2b4152",    # accent at 0.1 over the panel background
    "--border-color": FIELD_LINE,
    "--icon-color": MUTED,
    "--button-fg-light": ON_ACCENT,  # text on accent buttons: the accent is light, so the text is dark
    "--button-fg-text": TEXT,
    "--button-fg-disabled": DISABLED,
    "--button-bg-normal": ROW_LINE,
    "--button-bg-hover": HOVER,
    "--button-bg-alert": FAILURE,
}
# The setup wizard's dark sheet: each OrcaSlicer colour found there, and its OpenPrintHQ colour.
GUIDE_COLOURS = {
    "#efeff0": TEXT, "#B9B9BC": FIELD_LINE, "#2D2D31": PAGE_MID, "#939594": MUTED, "#161817": PAGE,
    "#009688": ACCENT, "#4A4A51": FIELD, "#BEBEC0": TEXT_2, "#4C4C55": HOVER,
}
# Selected rows in the wizard are accent coloured, so their text is dark.
GUIDE_SELECTED = ("\tbackground-color:#009688;\n\tcolor: #fff;", f"\tbackground-color:{ACCENT};\n\tcolor: {ON_ACCENT};")
# The wizard's own sheets (guide/<n>/*.css, guide/css/common.css) colour its title, loading line, links and
# selected region in Orca green. The dark sheet (loaded in dark mode only) gets the OpenPrintHQ values for them,
# with selectors that outrank the page sheets linked after it. The light values stay as they are.
GUIDE_DARK_EXTRA = f"""
/*---OpenPrintHQ: colours the wizard's other sheets set, in dark mode---*/
html
{{
	background-color: {PAGE_MID};
}}

html body #Title, html body #Title div, html body #LoadTip, html body .HyperLink
{{
	color: {ACCENT};
}}

html body #Title div.TitleUnselected
{{
	color: {TEXT_2};
}}

html body .RegionSelected, html body .RegionSelected:hover
{{
	background-color: {ACCENT};
	color: {ON_ACCENT};
}}
"""
FONT_OLD = 'font-family: "system-ui",'
FONT_NEW = 'font-family: Manrope, "system-ui",'


class ConvertError(SystemExit):
    pass


def text(root: Path, rel: str) -> str:
    path = root / rel
    if not path.is_file():
        raise ConvertError(f"convert: {rel}: missing from the upstream image")
    return path.read_text(encoding="utf-8")


def edit(root: Path, rel: str, old: str, new: str, count: int = 1) -> None:
    body = text(root, rel)
    found = body.count(old)
    if found != count:
        raise ConvertError(f"convert: {rel}: expected {count} of {old[:80]!r}, found {found}")
    (root / rel).write_text(body.replace(old, new), encoding="utf-8")


def need(root: Path, rel: str, anchor: str, at_least: int = 1) -> None:
    found = text(root, rel).count(anchor)
    if found < at_least:
        raise ConvertError(f"convert: {rel}: expected {anchor[:80]!r}, found {found}")


def copy_tree(src: Path, dst: Path) -> None:
    for path in sorted(src.rglob("*")):
        if path.is_file():
            target = dst / path.relative_to(src)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def dashboard(root: Path) -> None:
    src, dst = root / DASHBOARD_SRC, root / DASHBOARD
    text(root, f"{DASHBOARD_SRC}/index.html")
    # Selkies' own sheets: main-*.css (the toolbar's palette) and src-*.css (the page's, its menus and dialogs).
    found = {}
    for name in ("main", "src"):
        sheets = sorted((src / "assets").glob(f"{name}-*.css"))
        if len(sheets) != 1:
            raise ConvertError(f"convert: {DASHBOARD_SRC}/assets: expected one {name}-*.css, found {len(sheets)}")
        found[name] = str(sheets[0].relative_to(root))
    # The selectors and variables ahi-dashboard.css restyles.
    sheet = found["main"]
    need(root, sheet, ".sidebar,.stream-strip,.sidebar-skin,:root[data-layout=default] [data-slot=dialog-content]{--sk-accent:")
    need(root, sheet, ":root:not(.dark) .sidebar,:root:not(.dark) .sidebar-skin,")
    for anchor in (".sidebar h2{", ".theme-pill", ".toggle-indicator{background-color:var(--sk-accent",
                   ".sidebar-section-header h3", ".action-button", "--sk-wordmark-from", "--sk-surface-inset"):
        need(root, sheet, anchor)
    for anchor in ("--font-sans:", "--primary:", "--background-solid:", "--card-solid:", "--popover-solid:",
                   "--sidebar-primary:", ".dark{"):
        need(root, found["src"], anchor)
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, symlinks=True)
    rel = f"{DASHBOARD}/index.html"
    edit(root, rel, "<title>Selkies</title>", "<title>OrcaSlicer</title>")
    edit(root, rel, "</head>", '<link rel="stylesheet" crossorigin href="./ahi/ahi-dashboard.css"></head>')
    copy_tree(FILES / "dashboard", dst / "ahi")
    css = (dst / "ahi" / "ahi-dashboard.css").read_text(encoding="utf-8")
    if os.environ.get("AHI_SKIP_FONTS") != "1":
        for font in re.findall(r"url\(\./fonts/([^)]+)\)", css):
            if not (dst / "ahi" / "fonts" / font).is_file():
                raise ConvertError(f"convert: font {font} is missing (the Dockerfile's fonts stage puts it there)")


def window_manager(root: Path) -> None:
    """Selkies 2's window manager draws the title bars itself and reads no theme; only GTK's theme is added."""
    copy_tree(FILES / "themes", root / "usr/share/themes")


def _settings(body: str) -> dict[str, str]:
    """The key = value lines of a GTK settings.ini's [Settings] section."""
    found, section = {}, None
    for line in body.splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
        elif section == "Settings" and "=" in line and not line.startswith(("#", ";")):
            key, value = line.split("=", 1)
            found[key.strip()] = value.strip()
    return found


def gtk(root: Path) -> None:
    """The OpenPrintHQ settings in /etc/gtk-3.0/settings.ini: ours win, any other upstream setting stays (Selkies 2
    images ship one that names their icon theme)."""
    ours = _settings((FILES / "gtk-settings.ini").read_text(encoding="utf-8"))
    target = root / GTK_SETTINGS
    merged = _settings(target.read_text(encoding="utf-8")) if target.exists() else {}
    merged.update(ours)
    target.write_text("[Settings]\n" + "".join(f"{k}={v}\n" for k, v in merged.items()), encoding="utf-8")


def orca_web(root: Path) -> None:
    body = text(root, GLOBAL_CSS)
    match = re.search(r"@media \(prefers-color-scheme: dark\) \{\s*:root \{(?P<vars>.*?)\}\s*\}", body, re.S)
    if not match:
        raise ConvertError(f"convert: {GLOBAL_CSS}: the dark colour block was not found")
    block = match.group("vars")
    for name, value in GLOBAL_DARK.items():
        block, n = re.subn(r"(%s\s*:\s*)[^;]+;" % re.escape(name), r"\g<1>%s;" % value, block)
        if n != 1:
            raise ConvertError(f"convert: {GLOBAL_CSS}: expected one {name} in the dark block, found {n}")
    body = body[:match.start("vars")] + block + body[match.end("vars"):]
    (root / GLOBAL_CSS).write_text(body, encoding="utf-8")

    edit(root, GUIDE_DARK, *GUIDE_SELECTED)
    body = text(root, GUIDE_DARK)
    for old, new in GUIDE_COLOURS.items():
        body, n = re.subn(re.escape(old), new, body, flags=re.I)
        if n == 0:
            raise ConvertError(f"convert: {GUIDE_DARK}: expected {old}, found none")
    (root / GUIDE_DARK).write_text(body.rstrip("\n") + "\n" + GUIDE_DARK_EXTRA, encoding="utf-8")

    for rel in FONT_FILES:
        edit(root, rel, FONT_OLD, FONT_NEW)


def dark_by_default(root: Path) -> None:
    s6 = root / S6
    copy_tree(FILES / "s6", s6)
    for name in ("init-ahi-orca", "init-ahi-files", "init-ahi-browser", "init-ahi-farm", "init-ahi-dashboard"):
        (s6 / f"init-config-end/dependencies.d/{name}").touch()
        (s6 / f"user/contents.d/{name}").touch()
        os.chmod(s6 / f"{name}/run", 0o755)
    # B49: the inbox watcher, a longrun after the desktop (svc-selkies, which runs the session and its bus).
    (s6 / "user/contents.d/svc-ahi-inbox").touch()
    os.chmod(s6 / "svc-ahi-inbox/run", 0o755)


def browser(root: Path) -> None:
    """Q8: OrcaSlicer's sign-in pages and links open in the desktop's Firefox. The hardened desktop has no
    xdg-open; ahi-open-url (http and https only) stands in for it, is the default handler for web addresses, and
    Firefox runs with policies that keep it a browser for the web alone (no file:// pages, no developer tools,
    no saved passwords on a desktop that may be shared)."""
    if "Name=Firefox" not in text(root, FIREFOX_INI):
        raise ConvertError(f"convert: {FIREFOX_INI}: not Firefox")
    src = FILES / "browser"
    for name, rel, mode in (("ahi-open-url", OPENER, 0o755), ("ahi-open-url", XDG_OPEN, 0o755),
                            ("ahi-firefox", FIREFOX, 0o755), ("ahi_signins.py", SIGNINS, 0o755),
                            ("ahi-browser.desktop", BROWSER_DESKTOP, 0o644), ("mimeapps.list", MIMEAPPS, 0o644),
                            ("policies.json", FIREFOX_POLICIES, 0o644)):
        target = root / rel
        if target.exists():
            raise ConvertError(f"convert: {rel}: already in the upstream image")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / name, target)
        os.chmod(target, mode)
    # Firefox from the desktop's menu shares the sign-ins too (OPHQ-163).
    for rel in MENUS:
        menu = root / rel
        if menu.is_file():
            body = menu.read_text(encoding="utf-8")
            menu.write_text(body.replace("<command>/usr/bin/firefox</command>", f"<command>/{FIREFOX}</command>"),
                            encoding="utf-8")


def farm(root: Path) -> None:
    """Q9: OrcaSlicer prints to the hub's print queue. The farm leaves a connection in the inbox; ahi-farm-connect
    installs the add-on, gives it the farm's address and key, and adds the farm's printers (its docstring has the
    details). init-ahi-farm runs it before OrcaSlicer starts, svc-ahi-inbox when OrcaSlicer closes."""
    for src, rel in ((FILES / "farm" / "ahi-farm-connect", FARM_CONNECT),
                     (FILES / "farm" / "ahi-orca", ORCA_LAUNCHER),
                     (FILES / "inbox" / "ahi_session_env.py", SESSION_ENV)):
        target = root / rel
        if target.exists():
            raise ConvertError(f"convert: {rel}: already in the upstream image")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
        os.chmod(target, 0o755)
    # Selkies starts the autostart (copied to a new /config's labwc or openbox folder by init-selkies-config;
    # init-ahi-orca moves an unchanged older copy over), so OrcaSlicer gets the farm's address and key.
    for rel in AUTOSTARTS:
        edit(root, rel, "/opt/orcaslicer/AppRun", f"/{ORCA_LAUNCHER}")


def main(argv: list[str]) -> None:
    root = Path(argv[1] if len(argv) > 1 else "/").resolve()
    for rel in EDITED:
        text(root, rel)
    for rel in FOLDERS:
        if not (root / rel).is_dir():
            raise ConvertError(f"convert: {rel}/: missing from the upstream image")
    dashboard(root)
    window_manager(root)
    gtk(root)
    orca_web(root)
    dark_by_default(root)
    browser(root)
    farm(root)
    print("convert: done")


if __name__ == "__main__":
    main(sys.argv)
