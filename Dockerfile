# 1) build the web app
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npx vite build --outDir /web/dist --emptyOutDir

# 2) the app
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY qvc qvc
COPY config config
COPY samples samples
COPY run.py .
COPY --from=web /web/dist web/dist
ENV QVC_HOST=0.0.0.0 QVC_PORT=8090 QVC_DATA=/app/data \
    QVC_OLLAMA_URL=http://host.docker.internal:11434 QVC_MODEL=gemma4:e4b-it-qat
EXPOSE 8090
CMD ["python", "run.py"]
