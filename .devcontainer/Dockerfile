# DevContainer for Aegis-SPARK: Ubuntu 24.04 (Noble Numbat, multi-arch pinned)
FROM mcr.microsoft.com/devcontainers/base:ubuntu-24.04@sha256:d94c97dd9cacf183d0a6fd12a8e87b526e9e928307674ae9c94139139c0c6eae

ARG DEBIAN_FRONTEND=noninteractive
ARG ALR_VERSION=2.1.1
ARG PIXI_VERSION=v0.86.0

# Install system dependencies, cross-compilers, QEMU ARM64, and build utilities
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    ca-certificates \
    curl \
    gdb-multiarch \
    git \
    gcc-aarch64-linux-gnu \
    g++-aarch64-linux-gnu \
    ninja-build \
    pkg-config \
    qemu-system-arm \
    ipxe-qemu \
    unzip \
    wget \
    xz-utils \
    && rm -rf /var/lib/apt/lists/*

# Install Alire (alr) binary
RUN ARCH=$(uname -m) && \
    if [ "$ARCH" = "x86_64" ]; then \
        ALR_ARCH="x86_64"; \
    elif [ "$ARCH" = "aarch64" ]; then \
        ALR_ARCH="aarch64"; \
    else \
        ALR_ARCH="x86_64"; \
    fi && \
    curl -fsSL "https://github.com/alire-project/alire/releases/download/v${ALR_VERSION}/alr-${ALR_VERSION}-bin-${ALR_ARCH}-linux.zip" -o /tmp/alr.zip && \
    unzip -q /tmp/alr.zip -d /tmp/alr_extracted && \
    mv /tmp/alr_extracted/bin/alr /usr/local/bin/alr && \
    chmod +x /usr/local/bin/alr && \
    rm -rf /tmp/alr.zip /tmp/alr_extracted

# Install pinned Pixi package manager
RUN PIXI_VERSION="${PIXI_VERSION}" curl -fsSL "https://pixi.sh/install.sh" | bash && \
    mv /root/.pixi/bin/pixi /usr/local/bin/pixi && \
    chmod +x /usr/local/bin/pixi && \
    rm -rf /root/.pixi

USER vscode
ENV PATH="/home/vscode/.local/bin:/usr/local/bin:${PATH}"

WORKDIR /workspace
