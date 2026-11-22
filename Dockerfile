FROM --platform=linux/amd64 postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86 AS db_candidate
COPY --chmod=0755 build-smoke.sh /tmp/lajur-build-smoke.sh
RUN /tmp/lajur-build-smoke.sh && rm /tmp/lajur-build-smoke.sh
COPY --chmod=0755 bootstrap.sh /usr/local/bin/lajur-socket-bootstrap
COPY --chmod=0755 preflight.sh /usr/local/bin/lajur-qa-readonly-preflight
COPY --chmod=0755 preflight-observer.sh /usr/local/bin/lajur-preflight-observer
COPY --chmod=0755 entrypoint-observed.sh /usr/local/bin/lajur-db-entry-observed
RUN echo '28ff327434390cf08c14a2dffc54112eaad54f727581d16ec3befe35ba77f30a  /usr/local/bin/lajur-qa-readonly-preflight' | sha256sum -c - && sh -n /usr/local/bin/lajur-qa-readonly-preflight && sh -n /usr/local/bin/lajur-preflight-observer && sh -n /usr/local/bin/lajur-db-entry-observed
RUN echo '8da42eec298b7dde2188ae9d871ea79eaeaa63da88c4be1d64945ce9fd2c4178  /usr/local/bin/lajur-db-entry-observed' | sha256sum -c - && echo '2b33aa2b211aa5dee8af81cc24a1acdb0378526a8b64159468aee51a7d5a1f57  /usr/local/bin/lajur-preflight-observer' | sha256sum -c - && echo 'add88271a094279adb08890a5ed1884e5e21dfe297e1fe6831d7f51868dafa13  /usr/local/bin/lajur-socket-bootstrap' | sha256sum -c -
ENTRYPOINT ["/usr/local/bin/lajur-db-entry-observed"]
CMD []
