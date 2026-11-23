# Source-only review candidate; never a hosted release approval.
FROM --platform=linux/amd64 docker.io/library/python@sha256:f06d01d4ba3f8ad5af45a3ec87df19c1d317d8e8961edc0fabda61811af6f7cf AS dependencies
WORKDIR /build
COPY runtime/ /build/runtime/
COPY source-manifest.json verify_source.py inputs.json fetch_official_wheels.py requirements-linux.lock server-requirements.review.lock hosted_wsgi.py start.sh ./
RUN echo '7de7e758b48eb754891ca31ccd6197986453ccbcd71ac58c28745e3239a6e0aa  /build/source-manifest.json' | sha256sum -c - && echo 'cf06a3583244c0dcac8c57bd5f59d5dad482a4c04474427c991621eaee98d9a3  /build/verify_source.py' | sha256sum -c - && echo 'b07875f115154a1eb39d1614ab5d52def8584050bc5603b3bf63599b0c161ae7  /build/inputs.json' | sha256sum -c - && echo 'c5cdcc6ce8077e3897b27cf4a7736ef099b6425d4861c74625fc36dbf751ac63  /build/fetch_official_wheels.py' | sha256sum -c - && echo '227cb98bc3d2fac88721729f2c9b4952cd495fde3ed87db2379929099e95543a  /build/requirements-linux.lock' | sha256sum -c - && echo '0627d9aaba73b2b68a6a1ba798e1c63618d14ae9587379c6eeb4d97161d79fcc  /build/server-requirements.review.lock' | sha256sum -c - && echo 'ab70ef2f27417b9107dfbad84e776b5d065bb452857931dda926298e4e06d67d  /build/hosted_wsgi.py' | sha256sum -c - && echo '1ab659adc7b4713520d31426b502d55bda3982b8aeb1609d6a1c51aff5859097  /build/start.sh' | sha256sum -c -
RUN . /etc/os-release && test "$VERSION_CODENAME" = bookworm && python3 -c 'import sys; assert sys.version_info[:2] == (3,11)'
RUN python3 -B verify_source.py
RUN timeout 600s /bin/sh -c 'mkdir /build/wheelhouse && python3 -B fetch_official_wheels.py /build/wheelhouse && python3 -m pip install --no-index --find-links=/build/wheelhouse --require-hashes --prefix=/install -r requirements-linux.lock -r server-requirements.review.lock'

FROM --platform=linux/amd64 docker.io/library/python@sha256:f06d01d4ba3f8ad5af45a3ec87df19c1d317d8e8961edc0fabda61811af6f7cf AS closed_web
WORKDIR /app
COPY --from=dependencies /install/ /usr/local/
COPY --from=dependencies /build/runtime/ /app/
COPY --from=dependencies /build/hosted_wsgi.py /build/start.sh /app/
RUN python3 -m pip check
RUN python3 -B -c 'import django,psycopg,PIL,gunicorn,sqlglot; import hosted_wsgi as w; s=[]; b=b"".join(w.application({"PATH_INFO":"/ready","REQUEST_METHOD":"GET"},lambda status,headers:s.append(status))); assert s==["503 Service Unavailable"] and b==b"{\"status\":\"not ready\"}"'
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 65532:65532
RUN PORT=8000 /bin/sh /app/start.sh --check-config
STOPSIGNAL SIGTERM
ENTRYPOINT ["/bin/sh","/app/start.sh"]
CMD []
