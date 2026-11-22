# QA candidate. Default entrypoint remains the previously reviewed socket-only DB.
FROM --platform=linux/amd64 docker.io/library/python@sha256:f06d01d4ba3f8ad5af45a3ec87df19c1d317d8e8961edc0fabda61811af6f7cf AS dependencies
WORKDIR /build
COPY runtime/ /build/runtime/
COPY SOURCE-CANDIDATE.json build-allowlist.json runtime-allowlist.json inputs.json verify_context.py verify_build.py fetch_official_wheels.py requirements-linux.lock server-requirements.review.lock start.sh ./
COPY private/ /build/private/
COPY db-bootstrap.sh db-build-smoke.sh db-entrypoint.sh private-SHA256SUMS ./
RUN echo '087c904c25eaf99767a2b28e3f97849cc900b86d1f0e7dbe08599fe0c123ca5e  private-SHA256SUMS' | sha256sum -c - && sha256sum -c private-SHA256SUMS
RUN . /etc/os-release && test "$VERSION_CODENAME" = bookworm && python3 -c 'import sys; assert sys.version_info[:2] == (3,11)'
RUN python3 -B -c 'import verify_build; assert verify_build.verify_files()'
RUN mkdir /build/wheelhouse && python3 -B fetch_official_wheels.py /build/wheelhouse
RUN python3 -m pip install --no-index --find-links=/build/wheelhouse --require-hashes --prefix=/install -r requirements-linux.lock -r server-requirements.review.lock

FROM --platform=linux/amd64 docker.io/library/postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86 AS db_candidate
COPY --from=dependencies /usr/local/ /usr/local/
COPY --from=dependencies /install/ /usr/local/
COPY --from=dependencies /build/runtime/ /app/
COPY --from=dependencies /build/SOURCE-CANDIDATE.json /build/runtime-allowlist.json /build/start.sh /app/
COPY --from=dependencies /build/private/ /opt/lajur-private/
COPY --from=dependencies --chmod=0755 /build/private/tls-preflight.sh /usr/local/bin/lajur-tls-preflight
COPY --from=dependencies --chmod=0755 /build/db-bootstrap.sh /usr/local/bin/lajur-socket-bootstrap
COPY --from=dependencies --chmod=0755 /build/db-entrypoint.sh /usr/local/bin/lajur-db-entry
COPY --from=dependencies --chmod=0755 /build/db-build-smoke.sh /opt/lajur-private/db-build-smoke.sh
COPY --from=dependencies /build/private-SHA256SUMS /opt/lajur-private/private-SHA256SUMS
WORKDIR /app
RUN cmp /opt/lajur-private/entrypoint.sh /usr/local/bin/lajur-db-entry
RUN PYTHONPATH=/app:/opt/lajur-private python3 -B -c 'import phase_evidence; assert len(phase_evidence._runtime_manifest())==64'
RUN python3 -m pip check
RUN PYTHONPATH=/app:/opt/lajur-private python3 -B /opt/lajur-private/test_private_preflight.py
RUN PYTHONPATH=/app:/opt/lajur-private python3 -B /opt/lajur-private/test_inspect_broker.py
RUN PYTHONPATH=/app:/opt/lajur-private python3 -B /opt/lajur-private/test_allocate_qa.py
RUN PYTHONPATH=/app:/opt/lajur-private python3 -B /opt/lajur-private/test_install_draft_authority.py
RUN PYTHONPATH=/app:/opt/lajur-private python3 -B /opt/lajur-private/test_phase_evidence.py
RUN PYTHONPATH=/app:/opt/lajur-private python3 -B /opt/lajur-private/test_install_draft_migrations.py
RUN PYTHONPATH=/app:/opt/lajur-private python3 -B /opt/lajur-private/test_seed_demo_identity.py
RUN PYTHONPATH=/app:/opt/lajur-private python3 -B /opt/lajur-private/test_bootstrap_first.py
RUN timeout 180s /opt/lajur-private/db-build-smoke.sh
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENTRYPOINT ["/usr/local/bin/lajur-db-entry"]
CMD []
