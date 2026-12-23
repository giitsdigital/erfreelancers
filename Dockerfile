FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/data SITE_DIR=/app/site
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY site site
COPY server server
RUN useradd --system --uid 10001 --no-create-home app && mkdir /data && chown app /data
USER app
VOLUME /data
WORKDIR /app/server
EXPOSE 8018
# Only the shared Caddy container can reach this port, so its forwarded address is trusted.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8018", "--proxy-headers", "--forwarded-allow-ips", "*"]
