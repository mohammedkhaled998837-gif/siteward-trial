# Siteward in a container: the database on a volume so records
# survive the container.
FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY siteward ./siteward
RUN pip install --no-cache-dir . \
    && useradd --system --home /data siteward \
    && mkdir -p /data \
    && chown siteward /data

USER siteward
VOLUME ["/data"]
EXPOSE 8761
ENV SITEWARD_HOST=0.0.0.0 \
    SITEWARD_PORT=8761 \
    SITEWARD_DB=/data/siteward.db

# The Host check only accepts local names, so ask as localhost.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
    CMD python -c "import urllib.request; req = urllib.request.Request('http://127.0.0.1:8761/healthz', headers={'Host': 'localhost'}); urllib.request.urlopen(req, timeout=4)"

CMD ["python", "-m", "siteward"]
