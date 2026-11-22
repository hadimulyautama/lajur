FROM --platform=linux/amd64 postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86
COPY --chmod=0755 bootstrap.sh /usr/local/bin/lajur-socket-bootstrap
ENTRYPOINT ["/usr/local/bin/lajur-socket-bootstrap"]
CMD []
