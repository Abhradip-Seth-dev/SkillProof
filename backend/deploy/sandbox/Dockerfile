FROM python:3.11-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Core CLI tools + runtime deps for Node, pnpm, bun, git
RUN apt-get update && apt-get install -y --no-install-recommends \
      bash \
      ca-certificates \
      curl \
      git \
      unzip \
      xz-utils \
    && rm -rf /var/lib/apt/lists/*

# Install Node.js 20 LTS (works on both amd64 and arm64)
ARG NODE_VERSION=20.19.0
RUN ARCH="$(dpkg --print-architecture)" \
    && case "$ARCH" in \
         amd64) NODE_ARCH="x64" ;; \
         arm64) NODE_ARCH="arm64" ;; \
         *) echo "Unsupported architecture: $ARCH" && exit 1 ;; \
       esac \
    && curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-${NODE_ARCH}.tar.xz" -o /tmp/node.tar.xz \
    && tar -xJf /tmp/node.tar.xz -C /usr/local --strip-components=1 \
    && rm -f /tmp/node.tar.xz \
    && npm install -g pnpm

# Install Bun globally into /usr/local/bin so non-root UID 10001 can run it
RUN BUN_INSTALL=/usr/local curl -fsSL https://bun.sh/install | BUN_INSTALL=/usr/local bash \
    && chmod 755 /usr/local/bin/bun

# Non-root sandbox user matching SecurityPolicy (uid=10001, gid=10001)
RUN groupadd -g 10001 sandbox \
    && useradd -m -d /workspace -s /bin/bash -u 10001 -g 10001 sandbox \
    && mkdir -p /workspace \
    && chown 10001:10001 /workspace

ENV HOME=/workspace \
    TERM=xterm-256color \
    XDG_CACHE_HOME=/workspace/.cache \
    PIP_CACHE_DIR=/workspace/.cache/pip \
    PYTHONUSERBASE=/workspace/.local \
    npm_config_cache=/workspace/.cache/npm \
    npm_config_prefix=/workspace/.local \
    PNPM_HOME=/workspace/.local/share/pnpm \
    npm_config_store_dir=/workspace/.cache/pnpm-store \
    BUN_INSTALL=/workspace/.bun \
    PATH="/workspace/.local/bin:/workspace/.local/share/pnpm:/workspace/.bun/bin:/usr/local/bin:/usr/bin:/bin"

USER 10001:10001
WORKDIR /workspace

CMD ["sleep", "infinity"]
