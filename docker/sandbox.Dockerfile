FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    nodejs \
    default-jdk-headless \
    g++ \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -u 10001 sandbox
WORKDIR /workspace
USER sandbox
