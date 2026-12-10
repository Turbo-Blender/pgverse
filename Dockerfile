# Lokalna aplikacja PGVerse: Python + PySide6, bez Neo4j i bez API Cohere.
FROM python:3.11-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PGVERSE_DATA=/data \
    LANG=C.UTF-8

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
        libegl1 \
        libgomp1 \
        libxkbcommon0 \
        libdbus-1-3 \
        libfontconfig1 \
        libx11-6 \
        libxext6 \
        libxrender1 \
        fonts-dejavu-core \
        tesseract-ocr \
        tesseract-ocr-pol \
        poppler-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/pgverse

COPY requirements.txt ./
COPY app ./app
COPY rag_codes ./rag_codes
COPY charts ./charts
COPY schematics ./schematics
COPY ocr ./ocr

RUN pip install --no-cache-dir -r requirements.txt \
    && mkdir -p /data \
    && useradd --create-home --uid 1000 pgverse \
    && chown -R pgverse:pgverse /opt/pgverse /data

USER pgverse

VOLUME ["/data"]

CMD ["python", "-m", "app.main"]
