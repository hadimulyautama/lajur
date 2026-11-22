# QA build only. The final image cannot serve Lajur or PostgreSQL.
FROM --platform=linux/amd64 docker.io/library/python@sha256:07d4824036af339fa1b6ef769cc99d9c10a141769538b52b3b597c84f7a7b535 AS python-deps
WORKDIR /build
COPY runtime/ /build/runtime/
COPY SOURCE-CANDIDATE.json smoke-manifest.json inputs.json verify_context.py verify_smoke.py fetch_official_wheels.py requirements-linux.lock server-requirements.review.lock ./
RUN . /etc/os-release && test "$VERSION_CODENAME" = bookworm && python3 -c 'import sys; assert sys.version_info[:2] == (3,11)' && python3 -B verify_smoke.py && mkdir /build/wheelhouse && python3 -B fetch_official_wheels.py /build/wheelhouse && python3 -m pip install --no-index --find-links=/build/wheelhouse --require-hashes --prefix=/fixture-deps -r requirements-linux.lock -r server-requirements.review.lock

FROM --platform=linux/amd64 docker.io/library/postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86 AS fixture
COPY --from=python-deps /usr/local/ /usr/local/
COPY --from=python-deps /fixture-deps/ /usr/local/
WORKDIR /app
COPY --from=python-deps /build/runtime/ /app/
COPY qa/test_pg_drafts.py /app/qa/test_pg_drafts.py
COPY --chmod=0755 fixture-cluster.sh /app/qa/fixture-cluster.sh
RUN . /etc/os-release && test "$VERSION_CODENAME" = bookworm && ! ldd /usr/local/bin/python3.11 | grep -q 'not found' && python3 -B -c 'import sys, django, psycopg, PIL; from psycopg import pq; assert sys.version_info[:2] == (3,11); assert django.VERSION[:2] == (5,2); assert pq.__impl__ == "binary"' && python3 -m pip check && python3 -B -m py_compile /app/qa/test_pg_drafts.py
RUN timeout 600s /app/qa/fixture-cluster.sh && printf '%s\n' 'fixture completed' > /tmp/lajur-fixture-passed

FROM --platform=linux/amd64 docker.io/library/postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86 AS build-result
COPY --from=fixture /tmp/lajur-fixture-passed /lajur-fixture-passed
USER 65532:65532
ENTRYPOINT ["/bin/true"]
CMD []
