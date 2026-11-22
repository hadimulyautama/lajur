# Build-only inspection candidate. Never attach this image to a DB service.
FROM --platform=linux/amd64 docker.io/library/postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86
RUN set -eu; case "$(postgres --version)" in 'postgres (PostgreSQL) 18.7 '*) ;; *) exit 1;; esac; test -x /usr/local/bin/docker-entrypoint.sh; command -v openssl >/dev/null; printf '%s\n' 'postgres-18.7-build-inspection-ok'
ENTRYPOINT ["/bin/true"]
CMD []
