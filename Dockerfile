FROM --platform=linux/amd64 docker.io/library/python@sha256:f06d01d4ba3f8ad5af45a3ec87df19c1d317d8e8961edc0fabda61811af6f7cf
WORKDIR /app
COPY index.html core.js app.js lajur.css demo.css server.py /app/
RUN python3 -B -c 'import ast; from pathlib import Path; ast.parse(Path("/app/server.py").read_text()); assert b"DATA CONTOH" in Path("/app/index.html").read_bytes()'
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 65532:65532
ENTRYPOINT ["python3","-B","/app/server.py"]
