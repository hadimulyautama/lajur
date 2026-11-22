FROM --platform=linux/amd64 docker.io/library/python@sha256:f06d01d4ba3f8ad5af45a3ec87df19c1d317d8e8961edc0fabda61811af6f7cf AS dependencies
WORKDIR /build
COPY runtime/ /build/runtime/
COPY SOURCE-CANDIDATE.json build-allowlist.json runtime-allowlist.json inputs.json verify_context.py verify_build.py fetch_official_wheels.py requirements-linux.lock server-requirements.review.lock ./
COPY explore.py test_explore.py start-explore.sh .dockerignore SHA256SUMS ./
RUN echo "942742d45ba48a0402c7dd8ea948d7e2847645e68c01be013d9aebdc75902abe  SHA256SUMS" | sha256sum -c - && sha256sum -c SHA256SUMS
RUN . /etc/os-release && test "$VERSION_CODENAME" = bookworm && python3 -c 'import sys; assert sys.version_info[:2] == (3,11)'
RUN python3 -B -c 'import verify_build; assert verify_build.verify_files()'
RUN mkdir /build/wheelhouse && python3 -B fetch_official_wheels.py /build/wheelhouse
RUN python3 -m pip install --no-index --find-links=/build/wheelhouse --require-hashes --prefix=/install -r requirements-linux.lock -r server-requirements.review.lock
FROM --platform=linux/amd64 docker.io/library/python@sha256:f06d01d4ba3f8ad5af45a3ec87df19c1d317d8e8961edc0fabda61811af6f7cf
WORKDIR /app
COPY --from=dependencies /install/ /usr/local/
COPY --from=dependencies /build/runtime/ /app/
COPY explore.py test_explore.py /app/
RUN python3 -B test_explore.py
COPY start-explore.sh /app/start-explore.sh
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 65532:65532
ENTRYPOINT ["/bin/sh", "/app/start-explore.sh"]
