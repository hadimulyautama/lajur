# Draft-only review candidate: successful build is not deployment approval.
FROM --platform=linux/amd64 docker.io/library/python@sha256:f06d01d4ba3f8ad5af45a3ec87df19c1d317d8e8961edc0fabda61811af6f7cf AS dependencies
WORKDIR /build
COPY runtime/ /build/runtime/
COPY SOURCE-CANDIDATE.json build-allowlist.json runtime-allowlist.json inputs.json verify_context.py verify_build.py fetch_official_wheels.py requirements-linux.lock server-requirements.review.lock ./
RUN . /etc/os-release && test "$VERSION_CODENAME" = bookworm && python3 -c 'import sys; assert sys.version_info[:2] == (3,11)'
# Full verify_build.verify() intentionally stays held; this checks bytes only.
RUN python3 -B -c 'import verify_build; assert verify_build.verify_files()'
RUN mkdir /build/wheelhouse && python3 -B fetch_official_wheels.py /build/wheelhouse
RUN python3 -m pip install --no-index --find-links=/build/wheelhouse --require-hashes --prefix=/install -r requirements-linux.lock -r server-requirements.review.lock

FROM --platform=linux/amd64 docker.io/library/python@sha256:f06d01d4ba3f8ad5af45a3ec87df19c1d317d8e8961edc0fabda61811af6f7cf AS web
WORKDIR /app
COPY --from=dependencies /install/ /usr/local/
COPY --from=dependencies /build/runtime/ /app/
COPY --from=dependencies /build/SOURCE-CANDIDATE.json /build/runtime-allowlist.json /app/
COPY start.sh /app/start.sh
RUN python3 -m pip check
RUN python3 -B -c 'import django,psycopg,PIL,gunicorn,manual_pilot_bootstrap,draft_catalog_guard,draft_fence,draft_readiness'
RUN python3 -B -c 'from pathlib import Path; [compile(Path(p).read_bytes(),p,"exec") for p in ("draft_runtime.py","draft_views.py","draft_urls.py","draft_form_helpers.py")]'
# Verify the real entrypoint yields only 503 with empty configuration. No listener.
RUN env -i PATH=/usr/local/bin:/usr/bin:/bin python3 -B -c 'import manual_pilot_wsgi as w; s=[]; body=b"".join(w.application({"PATH_INFO":"/ready","REQUEST_METHOD":"GET"},lambda status,headers:s.append(status))); assert s==["503 Service Unavailable"] and body==b"{\"status\":\"not ready\"}"'
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 65532:65532
STOPSIGNAL SIGTERM
ENTRYPOINT ["/bin/sh", "/app/start.sh"]
