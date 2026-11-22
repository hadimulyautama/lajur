# syntax=docker/dockerfile:1
FROM --platform=linux/amd64 postgres:18.6-bookworm@sha256:02fb3245e038f33536cf13bc6c4e59f21d07b0cea3c1fe1c07c6e8aa8f083bcc AS qa
COPY --chown=postgres:postgres marker_schema_candidate.sql /tmp/marker_schema_candidate.sql
COPY --chown=postgres:postgres run_marker.sh /tmp/run_marker.sh
USER postgres
RUN --network=none timeout --signal=TERM --kill-after=15s 120s /bin/sh /tmp/run_marker.sh
FROM docker.io/library/python@sha256:07d4824036af339fa1b6ef769cc99d9c10a141769538b52b3b597c84f7a7b535 AS result
COPY --from=qa /tmp/marker-smoke-passed /marker-smoke-passed
USER 65532:65532
ENTRYPOINT ["python", "-c", "raise SystemExit(0)"]
