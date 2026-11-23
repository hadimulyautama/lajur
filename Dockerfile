# Source-only review candidate; never a hosted release approval.
FROM --platform=linux/amd64 docker.io/library/python@sha256:f06d01d4ba3f8ad5af45a3ec87df19c1d317d8e8961edc0fabda61811af6f7cf AS dependencies
WORKDIR /build
COPY runtime/ /build/runtime/
COPY source-manifest.json verify_source.py inputs.json fetch_official_wheels.py requirements-linux.lock server-requirements.review.lock hosted_wsgi.py start.sh ./
RUN echo '4ced6a8863e2c55c1555e92814af0cdaa5584b84c8f33189061938370b0919e9  /build/source-manifest.json' | sha256sum -c - && echo '5946a0e5210d222490449204493444088b19d19ac474982db8063239247f24c2  /build/verify_source.py' | sha256sum -c - && echo '9718e82b21f261596deb5fad3cd0491ef753306a969ad7d80eaea3ee7c66074a  /build/inputs.json' | sha256sum -c - && echo '1dcc53a5aad898380c6ed2b63e591112cd3786a3528827179b24dac796929879  /build/fetch_official_wheels.py' | sha256sum -c - && echo '227cb98bc3d2fac88721729f2c9b4952cd495fde3ed87db2379929099e95543a  /build/requirements-linux.lock' | sha256sum -c - && echo '0627d9aaba73b2b68a6a1ba798e1c63618d14ae9587379c6eeb4d97161d79fcc  /build/server-requirements.review.lock' | sha256sum -c - && echo 'ab70ef2f27417b9107dfbad84e776b5d065bb452857931dda926298e4e06d67d  /build/hosted_wsgi.py' | sha256sum -c - && echo '1ab659adc7b4713520d31426b502d55bda3982b8aeb1609d6a1c51aff5859097  /build/start.sh' | sha256sum -c -
RUN . /etc/os-release && test "$VERSION_CODENAME" = bookworm && python3 -c 'import sys; assert sys.version_info[:2] == (3,11)'
RUN python3 -B verify_source.py
RUN timeout 600s /bin/sh -c 'mkdir /build/wheelhouse && python3 -B fetch_official_wheels.py /build/wheelhouse && python3 -m pip install --no-index --find-links=/build/wheelhouse --require-hashes --prefix=/install -r requirements-linux.lock -r server-requirements.review.lock'

FROM --platform=linux/amd64 docker.io/library/python@sha256:f06d01d4ba3f8ad5af45a3ec87df19c1d317d8e8961edc0fabda61811af6f7cf
WORKDIR /app
COPY --from=dependencies /install/ /usr/local/
COPY --from=dependencies /build/runtime/ /app/
COPY explore.py example_data.py test_explore.py start-explore.sh /app/
COPY beta_static/ /app/beta_static/
RUN echo '97c4345cc41342af493bac75ddccde4bdbd14a35d5421a2087e6adeab5a62b9e  /app/explore.py' | sha256sum -c - && echo 'fef1c512dfa31f37ec217fc86af2b2cff7e0d10e089d6b9c2bc137ccf17797c0  /app/example_data.py' | sha256sum -c - && echo 'e16063bb46bd42909a2ba4fb6a429b40bcbe6971706137a9936bef6fb27fe802  /app/test_explore.py' | sha256sum -c - && echo 'a26ee4f998b5df14695edc7fccc836a268fd119992289ed826423fe8720e1a59  /app/start-explore.sh' | sha256sum -c - && echo 'da51da0b0cf8712a701f952cfd5ef36d480874827c4377dc50ab34f8a6ac5d07  /app/beta_static/manifest.webmanifest' | sha256sum -c - && echo '984b541a576b413355a65a49e7ff9dc74cb1e6a252b06686049a2ad6205d59c2  /app/beta_static/lajur-icon-180.png' | sha256sum -c - && echo '81e86f924a5b8e407a41d1c03d0bb44885c1738db575fc8f66cc02ecd9db765d  /app/beta_static/lajur-icon-192.png' | sha256sum -c - && echo 'ff933d1f71bc60c468128d88ef1d6ba86a6be79264b4b77e584a817bf94ab956  /app/beta_static/lajur-icon-512.png' | sha256sum -c -
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 65532:65532
RUN python3 -B test_explore.py
STOPSIGNAL SIGTERM
ENTRYPOINT ["/bin/sh","/app/start-explore.sh"]
CMD []
