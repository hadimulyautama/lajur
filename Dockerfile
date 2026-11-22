# QA build only. The final image cannot serve Lajur or PostgreSQL.
FROM --platform=linux/amd64 docker.io/library/python@sha256:f06d01d4ba3f8ad5af45a3ec87df19c1d317d8e8961edc0fabda61811af6f7cf AS python-deps
WORKDIR /build
COPY runtime/ /build/runtime/
COPY SOURCE-CANDIDATE.json smoke-manifest.json inputs.json verify_context.py verify_smoke.py fetch_official_wheels.py requirements-linux.lock server-requirements.review.lock ./
RUN . /etc/os-release && printf 'python image: %s\n' "$VERSION_CODENAME" && test "$VERSION_CODENAME" = bookworm
RUN python3 -c 'import sys; print("python version:",sys.version.split()[0]); assert sys.version_info[:2] == (3,11)'
RUN python3 -B verify_smoke.py
RUN mkdir /build/wheelhouse && python3 -B fetch_official_wheels.py /build/wheelhouse
RUN python3 -m pip install --no-index --find-links=/build/wheelhouse --require-hashes --prefix=/fixture-deps -r requirements-linux.lock -r server-requirements.review.lock

FROM --platform=linux/amd64 docker.io/library/postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86 AS fixture
COPY --from=python-deps /usr/local/ /usr/local/
COPY --from=python-deps /fixture-deps/ /usr/local/
WORKDIR /app
COPY --from=python-deps /build/runtime/ /app/
COPY qa/test_pg_drafts.py qa/install_draft_fixture.py qa/restore_fixture.py qa/test_restore_binary.py qa/test_install_draft_migrations.py /app/qa/
COPY qa/install_draft_migrations.py qa/migration-graph.json qa/seed_demo_identity.py /app/
COPY qa/bound_draft_store.py qa/draft_views.py qa/draft_form_helpers.py qa/draft_catalog_guard.py qa/draft_fence.py /app/
COPY qa/draft_tenant_rls_candidate.sql qa/0014_draft_audit_candidate.sql qa/rollback_fail_closed.sql qa/0015_draft_fence_candidate.sql /app/qa/
COPY --chmod=0755 fixture-cluster.sh /app/qa/fixture-cluster.sh
COPY qa-sha256.txt /app/qa-sha256.txt
RUN sha256sum -c /app/qa-sha256.txt
RUN . /etc/os-release && printf 'postgres image: %s\n' "$VERSION_CODENAME" && test "$VERSION_CODENAME" = bookworm
RUN ldd /usr/local/bin/python3.11 > /tmp/lajur-python-ldd.txt && cat /tmp/lajur-python-ldd.txt && ! grep -q 'not found' /tmp/lajur-python-ldd.txt
RUN python3 -B -c 'import sys, ssl, sqlite3, bz2, lzma, zlib, django, psycopg, PIL; from psycopg import pq; assert sys.version_info[:2] == (3,11); assert django.VERSION[:2] == (5,2); assert pq.__impl__ == "binary"; print("fixture Python imports passed")'
RUN python3 -m pip check
RUN python3 -B -m py_compile /app/qa/test_pg_drafts.py
RUN PYTHONPATH=/app python3 -B /app/qa/test_install_draft_migrations.py
RUN PYTHONPATH=/app python3 -B /app/qa/test_restore_binary.py
RUN timeout 600s /app/qa/fixture-cluster.sh && printf '%s\n' 'fixture completed' > /tmp/lajur-fixture-passed

FROM --platform=linux/amd64 docker.io/library/postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86 AS build-result
COPY --from=fixture /tmp/lajur-fixture-passed /lajur-fixture-passed
USER 65532:65532
ENTRYPOINT ["/bin/true"]
CMD []
