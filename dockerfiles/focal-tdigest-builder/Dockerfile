# vim:set ft=dockerfile:
#
# Builder image for tdigest packages targeting Ubuntu 20.04 (focal). One image
# builds every focal-buildable PostgreSQL major at once (PG 11..16 by default);
# the tdigest Debian packaging is multi-version by design (debian/pgversions +
# the pgxs_loop debhelper addon drive pg_buildext), so a single source build
# emits postgresql-<major>-tdigest for each major in one pass.
#
# Why this exists:
#   apt.postgresql.org (PGDG) no longer ships focal binaries -- focal-pgdg 404s
#   and the apt-archive mirror is frozen. New releases have to be rebuilt
#   from upstream source.
#
# Strategy:
#   - Upstream source: latest GitHub release asset and its published SHA-256,
#     or a specific tag tarball with an explicitly supplied checksum.
#   - Debian packaging: the frozen focal-era debian/ from PGDG's last focal
#     tdigest source package, selected and fetched with `apt-get source`
#     so it is authenticated by the archive's signed Release.
#   - Build tooling restored from the PGDG *archive*, which keeps the removed
#     focal-pgdg suite.
#
# The heavy lifting lives in scripts/build_tdigest_focal (the entrypoint).
FROM ubuntu:20.04
ARG DEBIAN_FRONTEND=noninteractive

# PGDG repository signing key fingerprint:
#   B97B 0AFC AA1A 47F0 44F2  44A0 7FCC 7D46 ACCC 4CF8
RUN set -ex; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates curl gnupg; \
    install -d /usr/share/keyrings; \
    curl -fsSL https://www.postgresql.org/media/keys/ACCC4CF8.asc \
      | gpg --dearmor -o /usr/share/keyrings/pgdg-archive.gpg; \
    # 'main' carries the build tooling, the tdigest source package and the PG11
    # binaries; PG12..16 are each a separate component.
    echo "deb [signed-by=/usr/share/keyrings/pgdg-archive.gpg] https://apt-archive.postgresql.org/pub/repos/apt focal-pgdg main 11 12 13 14 15 16" \
      > /etc/apt/sources.list.d/pgdg-archive.list; \
    echo "deb-src [signed-by=/usr/share/keyrings/pgdg-archive.gpg] https://apt-archive.postgresql.org/pub/repos/apt focal-pgdg main 11 12 13 14 15 16" \
      >> /etc/apt/sources.list.d/pgdg-archive.list; \
    apt-get update; \
    # base build tooling; per-build Build-Depends are resolved at run time by
    # scripts/build_tdigest_focal via mk-build-deps against debian/control.
    apt-get install -y --no-install-recommends \
        build-essential \
        devscripts \
        equivs \
        fakeroot \
        quilt \
        dpkg-dev \
        debhelper \
        dh-exec \
        jq \
        unzip \
        postgresql-common-dev \
        postgresql-server-dev-all \
        xz-utils; \
    rm -rf /var/lib/apt/lists/*

# Fail the image build early if the archived focal-pgdg debhelper (>= 13) is not
# what we picked up (debhelper-compat (= 13) is required by the packaging).
RUN dpkg-query -W -f='${Package} ${Version}\n' debhelper postgresql-common-dev dh-exec \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' debhelper)" ge 13

COPY scripts/build_tdigest_focal /usr/local/bin/build_tdigest_focal
COPY scripts/resolve_tdigest_focal /usr/local/bin/resolve_tdigest_focal
COPY scripts/install_focal_pg_debs /usr/local/bin/install_focal_pg_debs
RUN chmod +x /usr/local/bin/build_tdigest_focal

VOLUME /packages
ENTRYPOINT ["/usr/local/bin/build_tdigest_focal"]
