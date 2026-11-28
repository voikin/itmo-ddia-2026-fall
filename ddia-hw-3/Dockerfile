FROM rust:1.88-bookworm AS build
RUN apt-get update && apt-get install -y --no-install-recommends cmake && rm -rf /var/lib/apt/lists/*
WORKDIR /build
COPY Cargo.toml Cargo.lock *.sql ./
COPY src src
RUN cargo build --locked --release --bins

FROM debian:bookworm-slim
COPY --from=build /build/target/release/producer /build/target/release/consumer /usr/local/bin/
