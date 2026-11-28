FROM rust:1.88-bookworm AS build
RUN apt-get update && apt-get install -y --no-install-recommends cmake && rm -rf /var/lib/apt/lists/*
WORKDIR /build
COPY Cargo.toml Cargo.lock *.sql ./
COPY src src
RUN cargo build --locked --release --bins

FROM python:3.12-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir confluent-kafka==2.8.2
COPY --from=build /build/target/release/producer /build/target/release/consumer /usr/local/bin/
COPY common.py verify.py *.sql ./
ENV PYTHONUNBUFFERED=1
