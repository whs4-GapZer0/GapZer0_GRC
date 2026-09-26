FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY BE/requirements.txt /tmp/requirements.txt
RUN apt-get update \
    && apt-get install --yes --no-install-recommends xmlsec1 \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir --requirement /tmp/requirements.txt \
    && addgroup --system --gid 10001 gapzero \
    && adduser --system --uid 10001 --ingroup gapzero gapzero

COPY BE /app/BE
COPY database /app/database
COPY docs/gapzero-openapi-v1.yaml /app/docs/gapzero-openapi-v1.yaml

WORKDIR /app/BE
USER gapzero

EXPOSE 8000

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", "--timeout", "120", "wsgi:app"]
