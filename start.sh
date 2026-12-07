#!/usr/bin/env sh
# Quantum Vendor Check - start on macOS / Linux
cd "$(dirname "$0")"
command -v docker >/dev/null || { echo "Docker is required"; exit 1; }
docker compose up -d --build && echo "Running at http://localhost:8090"
