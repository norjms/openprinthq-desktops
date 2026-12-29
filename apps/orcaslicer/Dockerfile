# openprinthq-orcaslicer: linuxserver.io's OrcaSlicer image, restyled for OpenPrintHQ by convert/convert.py.
# Built from the repository root: docker build -f apps/orcaslicer/Dockerfile .
#
# The image comes from upstream.env (passed as build arguments by the release build): its
# version tag and the digest that tag must be, so a moved tag fails the build instead of changing what is
# built. The conversion changes visuals and opening files the farm sends (B49), not OrcaSlicer. Where upstream.env names
# a fork's release (ORCA_FORK_*), OrcaSlicer itself is that release's AppImage instead of linuxserver.io's build.

# The defaults are upstream.env's values, so a plain "docker build -f apps/orcaslicer/Dockerfile ." builds the pinned image; the tests
# check the two agree.
ARG ORCASLICER_IMAGE=lscr.io/linuxserver/orcaslicer
ARG ORCASLICER_VERSION=v2.5.5-ls61
ARG ORCASLICER_DIGEST=sha256:b1a592bfb9a52bca6b5d7bbe01ee6c57531f0a5840bed88d967559f67472e159

# The web fonts for the desktop's page (Manrope, Sora, JetBrains Mono), from the fontsource packages.
FROM node:22-alpine AS fonts
ARG FONTSOURCE_VERSION=5.3.0
WORKDIR /pack
RUN npm pack --silent "@fontsource/manrope@${FONTSOURCE_VERSION}" "@fontsource/sora@${FONTSOURCE_VERSION}" \
      "@fontsource/jetbrains-mono@${FONTSOURCE_VERSION}" \
 && mkdir -p /fonts \
 && for f in *.tgz; do mkdir -p "x/$f" && tar -xzf "$f" -C "x/$f"; done \
 && cp x/*manrope*/package/files/manrope-latin-400-normal.woff2 x/*manrope*/package/files/manrope-latin-500-normal.woff2 \
       x/*manrope*/package/files/manrope-latin-600-normal.woff2 x/*manrope*/package/files/manrope-latin-700-normal.woff2 \
       x/*sora*/package/files/sora-latin-500-normal.woff2 \
       x/*jetbrains*/package/files/jetbrains-mono-latin-400-normal.woff2 /fonts/ \
 && cp x/*manrope*/package/LICENSE /fonts/OFL-Manrope.txt \
 && cp x/*sora*/package/LICENSE /fonts/OFL-Sora.txt \
 && cp x/*jetbrains*/package/LICENSE /fonts/OFL-JetBrainsMono.txt

FROM ${ORCASLICER_IMAGE}:${ORCASLICER_VERSION}@${ORCASLICER_DIGEST}
# The system's updates; a new date brings newer ones in (common/updates.sh).
ARG OS_UPDATES=2026-12-23
COPY common/updates.sh /tmp/updates.sh
RUN sh /tmp/updates.sh python3-setuptools && rm /tmp/updates.sh
ENV START_DOCKER=false
ARG ORCASLICER_VERSION
# Manrope and JetBrains Mono for OrcaSlicer's own windows (GTK), from Debian (SIL OFL 1.1). nftables for the
# installer's egress rules: the desktop's router runs this image, and each desktop gets its route and rules
# (manager.egress in openprinthq-installer); linuxserver.io's Selkies 2 images no longer ship it.
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install --no-install-recommends -y fonts-manrope fonts-jetbrains-mono \
      nftables \
 && fc-cache -f \
 && apt-get clean \
 && rm -rf /var/lib/apt/lists/* /var/tmp/* /tmp/*
# OrcaSlicer from a fork's release (upstream.env's ORCA_FORK_* lines), in place of linuxserver.io's build, with the
# Linux Open Bamboo network plug-in and the start-up step that installs it into each person's OrcaSlicer.
# Both are checked against their SHA-256. With ORCA_FORK_TAG empty, linuxserver.io's OrcaSlicer stays.
ARG ORCA_FORK_REPO=norjms/OrcaSlicer
ARG ORCA_FORK_TAG=v2.6.0-h3c-230a278
ARG ORCA_FORK_COMMIT=06e9e3fbb9410813e29628b8ff388147f544166f
ARG ORCA_FORK_VERSION=2.6.0
ARG ORCA_FORK_AMD64_FILE=OrcaSlicer_Linux_AppImage_Ubuntu2404_V2.6.0-h3c-230a278.AppImage
ARG ORCA_FORK_AMD64_SHA256=258bda8a1fa08204d2252112087f159a4ad5149096ac0ecf86971d719c1de160
ARG ORCA_FORK_ARM64_FILE=OrcaSlicer_Linux_AppImage_Ubuntu2404_aarch64_V2.6.0-h3c-230a278.AppImage
ARG ORCA_FORK_ARM64_SHA256=24e8b9d756321e07c473685dea64dee45ee130ae9438e623ad7b13bca4bc34b7
ARG ORCA_FORK_OBN_AMD64_FILE=open-bamboo-networking_02.08.04.99-d1d91e7_linux_amd64.tar.gz
ARG ORCA_FORK_OBN_AMD64_SHA256=8f1da67d236331bc073a2c663261d16a90d3e0cefbbeee6896dc5614155cf729
ARG ORCA_FORK_OBN_ARM64_FILE=open-bamboo-networking_02.08.04.99-d1d91e7_linux_arm64.tar.gz
ARG ORCA_FORK_OBN_ARM64_SHA256=f93900981d91be8151035eda166e0064451649a45496767c9ade709107e859e6
ARG TARGETARCH
COPY apps/orcaslicer/fork/ /tmp/ahi-fork/
RUN set -eu; \
    if [ -z "$ORCA_FORK_TAG" ]; then rm -rf /tmp/ahi-fork; exit 0; fi; \
    base="https://github.com/${ORCA_FORK_REPO}/releases/download/${ORCA_FORK_TAG}"; \
    case "$TARGETARCH" in \
      amd64) app="$ORCA_FORK_AMD64_FILE"; app_sum="$ORCA_FORK_AMD64_SHA256"; obn="$ORCA_FORK_OBN_AMD64_FILE"; obn_sum="$ORCA_FORK_OBN_AMD64_SHA256" ;; \
      arm64) app="$ORCA_FORK_ARM64_FILE"; app_sum="$ORCA_FORK_ARM64_SHA256"; obn="$ORCA_FORK_OBN_ARM64_FILE"; obn_sum="$ORCA_FORK_OBN_ARM64_SHA256" ;; \
      *) echo "no OrcaSlicer fork build for $TARGETARCH" >&2; exit 1 ;; \
    esac; \
    cd /tmp; \
    curl -fsSL -o orca.app "$base/$app"; echo "$app_sum  orca.app" | sha256sum -c -; \
    curl -fsSL -o obn.tgz "$base/$obn"; echo "$obn_sum  obn.tgz" | sha256sum -c -; \
    chmod +x orca.app; \
    printf '\000\000\000' | dd of=orca.app bs=1 seek=8 count=3 conv=notrunc status=none; \
    ./orca.app --appimage-extract >/dev/null; \
    rm -rf /opt/orcaslicer && mv squashfs-root /opt/orcaslicer && rm -f orca.app; \
    grep -q GDK_BACKEND /opt/orcaslicer/AppRun || sed -i "1a export GDK_BACKEND=x11" /opt/orcaslicer/AppRun; \
    find /opt/orcaslicer -type d -exec chmod 755 {} +; \
    mkdir -p /opt/obn && tar -xzf obn.tgz -C /opt/obn && rm -f obn.tgz; \
    chmod 755 /opt/obn && chmod 644 /opt/obn/*.so; \
    install -D -m 0755 /tmp/ahi-fork/custom-cont-init.d/50-obn-plugins /custom-cont-init.d/50-obn-plugins; \
    install -D -m 0755 /tmp/ahi-fork/ahi-bambu-cloud /usr/local/bin/ahi-bambu-cloud; \
    rm -rf /tmp/ahi-fork
# Q9: the OrcaSlicer add-on (OpenPrintHQ Print Queue, AGPL-3.0) that prints to the hub's queue, from
# norjms/openprinthq (farm/control-plane/orcaslicer-addon) at a pinned commit, checked against its hash.
# ahi-farm-connect installs it for the person. 0.16.0: the OpenPrintHQ panel (Send held or into a project), project
# versions, one job per plate; 0.16.1 does not upload the same plate into a version again after a restart.
ARG ADDON_COMMIT=c755b31e11a525fc94ad8a55f18e76f84833ca74
ARG ADDON_SHA256=eb150995edf3893088f42127350339aad2b551e0ccaee21310ac80a92f767f29
RUN mkdir -p /opt/ahi/addon \
 && curl -fsSL -o /opt/ahi/addon/openprinthq_print_queue.py \
      "https://raw.githubusercontent.com/norjms/openprinthq/${ADDON_COMMIT}/farm/control-plane/orcaslicer-addon/plugin/openprinthq_print_queue.py" \
 && echo "${ADDON_SHA256}  /opt/ahi/addon/openprinthq_print_queue.py" | sha256sum -c - \
 && chmod 644 /opt/ahi/addon/openprinthq_print_queue.py
COPY apps/orcaslicer/convert /tmp/ahi-convert
COPY --from=fonts /fonts /tmp/ahi-convert/files/dashboard/fonts
RUN python3 /tmp/ahi-convert/convert.py / && rm -rf /tmp/ahi-convert
COPY LICENSE apps/orcaslicer/NOTICE LICENSES /usr/share/doc/openprinthq-orcaslicer/
# The OpenPrintHQ page: Selkies 2 serves this folder in place of the web client inside its binary. DASHBOARD
# stays for installers that still set it (Selkies 2 reads it only for the "wish" layout). The desktop's window
# manager keeps to its dark scheme. Selkies writes its own GTK settings into the person's folder at each start, which
# would put Adwaita's colors in place of ours; GTK_THEME stands above them. Q8: web addresses OrcaSlicer opens go to the desktop's Firefox (convert.py's
# browser step).
ENV SELKIES_WEB_ROOT=/usr/share/selkies/artisanhub-dashboard \
    SELKIES_COLOR_SCHEME=dark \
    GTK_THEME=ArtisanHub \
    DASHBOARD=artisanhub-dashboard \
    TITLE=OrcaSlicer \
    BROWSER=/usr/local/bin/ahi-open-url
LABEL org.opencontainers.image.title="openprinthq-orcaslicer" \
      org.opencontainers.image.source="https://github.com/norjms/openprinthq-orcaslicer" \
      org.opencontainers.image.description="OrcaSlicer in a web desktop, in the OpenPrintHQ look, built from linuxserver.io's orcaslicer ${ORCASLICER_VERSION}, OrcaSlicer from ${ORCA_FORK_REPO} ${ORCA_FORK_TAG}" \
      org.opencontainers.image.licenses="GPL-3.0-only AND AGPL-3.0-only" \
      org.opencontainers.image.version="${ORCASLICER_VERSION}"
