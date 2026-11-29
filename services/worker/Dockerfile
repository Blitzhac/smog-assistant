FROM python:3.11-slim
RUN groupadd -r vayu && useradd -r -g vayu -u 10001 vayu
WORKDIR /app
COPY packages/engine /tmp/engine
COPY services/api /tmp/api
COPY services/worker /app
RUN pip install --no-cache-dir /tmp/engine /tmp/api /app && rm -rf /tmp/engine /tmp/api
USER 10001
CMD ["arq", "worker.settings.WorkerSettings"]
