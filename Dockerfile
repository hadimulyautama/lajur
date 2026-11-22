# Build-only test; final image has no PostgreSQL listener or fixture credentials.
FROM --platform=linux/amd64 docker.io/library/postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86 AS fixture
COPY fixture-hba.conf test-private-tls.sh tls-preflight.sh SHA256SUMS /app/
RUN echo "c31e7fd8a914a6b90552fc74293a987988cfd85942a415f476312e49ba3be8a9  /app/SHA256SUMS" | sha256sum -c - && cd /app && sha256sum -c SHA256SUMS
COPY --chmod=0755 tls-preflight.sh /usr/local/bin/lajur-tls-preflight
COPY --chmod=0755 test-private-tls.sh /app/test-private-tls.sh
RUN timeout 300s /app/test-private-tls.sh && printf '%s\n' 'fixture completed' > /tmp/fixture-passed
FROM --platform=linux/amd64 docker.io/library/postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86
COPY --from=fixture /tmp/fixture-passed /fixture-passed
USER 65532:65532
ENTRYPOINT ["/bin/true"]
CMD []
