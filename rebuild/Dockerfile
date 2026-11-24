FROM --platform=linux/amd64 docker.io/library/python@sha256:f06d01d4ba3f8ad5af45a3ec87df19c1d317d8e8961edc0fabda61811af6f7cf
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY rebuild/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY rebuild/app/ /app/app/
COPY rebuild/start.py /app/start.py
USER 65532:65532
CMD ["python", "-B", "/app/start.py"]
