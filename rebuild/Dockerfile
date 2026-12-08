# Official version/digest pins. Independent frontend/backend builds.
ARG RUST_IMAGE=docker.io/library/rust@sha256:b36c246742b4d323472588f789601be34eb4af053255e2af53969078ee8dcec7
ARG NODE_IMAGE=docker.io/library/node@sha256:43aeff40f4afc22e83f7589a2f37e111cff5ca84529571f1c8415bcc5fcc21b2
FROM ${RUST_IMAGE} AS rustbuild
WORKDIR /build/backend
COPY backend/Cargo.toml backend/Cargo.lock ./
COPY backend/src/ ./src/
RUN CARGO_BUILD_JOBS=1 cargo build --release --locked --features runtime --bin lajur-api

FROM ${NODE_IMAGE} AS frontendbuild
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts
COPY frontend/src/ ./src/
COPY frontend/index.html frontend/tsconfig.json frontend/vite.config.ts ./
RUN npm run build

FROM --platform=linux/amd64 docker.io/library/python@sha256:f06d01d4ba3f8ad5af45a3ec87df19c1d317d8e8961edc0fabda61811af6f7cf
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY rebuild/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY rebuild/app/ /app/app/
COPY rebuild/start.py /app/start.py
COPY --from=rustbuild /build/backend/target/release/lajur-api /app/bin/lajur-api
COPY --from=frontendbuild /build/frontend/dist/ /app/frontend/dist/
USER 65532:65532
CMD ["python", "-B", "/app/start.py"]
