FROM --platform=linux/amd64 postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86 AS db_candidate
COPY classify-defaults.sql inspect-default.sql /tmp/
COPY --chmod=0755 build-smoke.sh /tmp/lajur-build-smoke.sh
RUN /tmp/lajur-build-smoke.sh && rm /tmp/lajur-build-smoke.sh
COPY --chmod=0755 bootstrap.sh /usr/local/bin/lajur-socket-bootstrap
COPY --chmod=0644 classify-defaults.sql inspect-default.sql /usr/local/share/lajur/
RUN echo '8b1d8b2d9bd4c39f9df1c2ea3658c435c2f3fadf082e2ba032894f385172a859  /usr/local/share/lajur/classify-defaults.sql' | sha256sum -c - && echo 'f5b410b03a379769811d404aa3b8815681077fd198257e5e7d797b6e16bb5a03  /usr/local/share/lajur/inspect-default.sql' | sha256sum -c -
COPY --chmod=0755 preflight.sh /usr/local/bin/lajur-qa-readonly-preflight
COPY --chmod=0755 preflight-observer.sh /usr/local/bin/lajur-preflight-observer
COPY --chmod=0755 entrypoint-observed.sh /usr/local/bin/lajur-db-entry-observed
RUN echo 'cb7bd08aa10217b617f4285b17b42d7e2d16ebf79a21a7bc24c32a9834a5e6af  /usr/local/bin/lajur-qa-readonly-preflight' | sha256sum -c - && sh -n /usr/local/bin/lajur-qa-readonly-preflight && sh -n /usr/local/bin/lajur-preflight-observer && sh -n /usr/local/bin/lajur-db-entry-observed
RUN echo '8da42eec298b7dde2188ae9d871ea79eaeaa63da88c4be1d64945ce9fd2c4178  /usr/local/bin/lajur-db-entry-observed' | sha256sum -c - && echo '1e4b821b9252d2164422ede04f74da9de8df6b93c6908a9c7404f722074df7b4  /usr/local/bin/lajur-preflight-observer' | sha256sum -c - && echo 'add88271a094279adb08890a5ed1884e5e21dfe297e1fe6831d7f51868dafa13  /usr/local/bin/lajur-socket-bootstrap' | sha256sum -c -
COPY --chmod=0755 test-wrapper-build.sh /tmp/lajur-test-wrapper.sh
RUN /tmp/lajur-test-wrapper.sh && rm /tmp/lajur-test-wrapper.sh
ENTRYPOINT ["/usr/local/bin/lajur-db-entry-observed"]
CMD []
