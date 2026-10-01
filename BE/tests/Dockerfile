# Isolated test dependencies; production BE/Dockerfile is unchanged.
FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/BE:/app/BE/tests
WORKDIR /app
COPY BE/requirements*.txt ./BE/
RUN apt-get update \
    && apt-get install --yes --no-install-recommends xmlsec1 \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -r BE/requirements-dev.txt \
    && addgroup --system --gid 10001 gapzero \
    && adduser --system --uid 10001 --ingroup gapzero gapzero \
    && mkdir /qa && chown gapzero:gapzero /qa
COPY BE ./BE
COPY database ./database
COPY docs/gapzero-openapi-v1.yaml ./docs/gapzero-openapi-v1.yaml
USER gapzero
CMD ["python", "-m", "unittest", "discover", "-s", "BE/tests", "-v"]
