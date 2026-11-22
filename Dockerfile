# Review-only self-contained context; do not deploy without acceptance.
FROM docker.io/library/python@sha256:07d4824036af339fa1b6ef769cc99d9c10a141769538b52b3b597c84f7a7b535 AS dependencies
WORKDIR /build
COPY runtime/ /build/runtime/

COPY SOURCE-CANDIDATE.json build-allowlist.json inputs.json verify_context.py verify_build.py fetch_official_wheels.py requirements-linux.lock server-requirements.review.lock ./
RUN timeout 600s /bin/sh -c 'python -B verify_build.py && mkdir /build/wheelhouse && python -B fetch_official_wheels.py /build/wheelhouse && python -m pip install --no-index --find-links=/build/wheelhouse --require-hashes --prefix=/install -r requirements-linux.lock -r server-requirements.review.lock'
FROM docker.io/library/python@sha256:07d4824036af339fa1b6ef769cc99d9c10a141769538b52b3b597c84f7a7b535 AS review
WORKDIR /app
COPY --from=dependencies /install/ /usr/local/
COPY --from=dependencies /build/runtime/ /app/
COPY --from=dependencies /build/SOURCE-CANDIDATE.json /app/SOURCE-CANDIDATE.json
COPY --from=dependencies /build/build-allowlist.json /app/runtime-allowlist.json
COPY start.sh /app/start.sh
RUN timeout 60s python -m pip check && PYTHONDONTWRITEBYTECODE=1 timeout 60s python -B -c "import django,psycopg,PIL,gunicorn,manual_pilot_bootstrap,canonical_browser_boundary,django_runtime.standalone_manual_bridge,lajur.standalone_bridge_context,lajur.manual_pilot_views,standalone_lock_protocol,identity_target_check,verified_standalone,pilot_registry_installation,pilot_readiness,railway_health_gate,deployment_evidence,operator_registry,deployment_trust_anchor,railway_runtime_materializer"
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 65532:65532
RUN set +e; PORT=8000 timeout 20s /bin/sh /app/start.sh --check-config > /tmp/lajur-smoke.log 2>&1; status=$?; set -e; test "$status" -eq 1; grep -Fq "Hosted host configuration invalid" /tmp/lajur-smoke.log; rm /tmp/lajur-smoke.log
STOPSIGNAL SIGTERM
ENTRYPOINT ["/bin/sh", "/app/start.sh"]
