FROM postgres:16
RUN apt-get update \
    && apt-get install -y --no-install-recommends gnupg openssl \
    && rm -rf /var/lib/apt/lists/*
