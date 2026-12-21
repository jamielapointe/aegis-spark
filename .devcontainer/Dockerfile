# DevContainer for Aegis-SPARK: Ubuntu 24.04 (Noble Numbat, multi-arch digest-pinned)
FROM mcr.microsoft.com/devcontainers/base:ubuntu-24.04@sha256:d94c97dd9cacf183d0a6fd12a8e87b526e9e928307674ae9c94139139c0c6eae

SHELL ["/bin/bash", "-euxo", "pipefail", "-c"]

ARG DEBIAN_FRONTEND=noninteractive
ARG ALR_VERSION=2.1.1
ARG ALR_SHA256_X86_64=09c66bcd8c35dd4b97b72c3d9b76e44caa6964a2db35aba069f396f00f1f64c7
ARG ALR_SHA256_AARCH64=d76c93ad3dc631826144e10bdabc6b3bf98783805bebfd5e4a0e852dd524d812
ARG PIXI_VERSION=v0.86.0
ARG PIXI_SHA256_X86_64=2cc953162d7e5d2023d2063743c7c7a1a1f3230d603e25203943246309803479
ARG PIXI_SHA256_AARCH64=48e8d872a91128a0340cab0a3daa0318fc725196a243b1405ce1c3be77b49325

# Install system dependencies, AArch64 cross-compilers, QEMU system/user emulators, and utilities
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    ca-certificates \
    curl \
    g++-aarch64-linux-gnu \
    gcc-aarch64-linux-gnu \
    gdb-multiarch \
    git \
    ipxe-qemu \
    ninja-build \
    pkg-config \
    qemu-system-arm \
    qemu-user \
    unzip \
    wget \
    xz-utils \
    && apt-get clean \
    && find /var/lib/apt/lists -mindepth 1 -delete

# Install Alire (alr) release binary with SHA-256 checksum verification
RUN ARCH="$(uname -m)" && \
    if [ "$ARCH" = "x86_64" ]; then \
        ALR_ARCH="x86_64"; \
        ALR_SHA256="${ALR_SHA256_X86_64}"; \
    elif [ "$ARCH" = "aarch64" ]; then \
        ALR_ARCH="aarch64"; \
        ALR_SHA256="${ALR_SHA256_AARCH64}"; \
    else \
        echo "Unsupported architecture: $ARCH" >&2; \
        exit 1; \
    fi && \
    curl -fsSL "https://github.com/alire-project/alire/releases/download/v${ALR_VERSION}/alr-${ALR_VERSION}-bin-${ALR_ARCH}-linux.zip" -o /tmp/alr.zip && \
    if [ "${ALR_VERSION}" = "2.1.1" ]; then \
        echo "${ALR_SHA256}  /tmp/alr.zip" | sha256sum -c -; \
    fi && \
    unzip -q /tmp/alr.zip -d /tmp/alr_extracted && \
    install -m 0755 /tmp/alr_extracted/bin/alr /usr/local/bin/alr && \
    find /tmp/alr_extracted -delete && \
    rm -f /tmp/alr.zip

# Install pinned Pixi release archive with SHA-256 checksum verification
RUN ARCH="$(uname -m)" && \
    PIXI_VER="${PIXI_VERSION#v}" && \
    if [ "$ARCH" = "x86_64" ]; then \
        PIXI_ARCH="x86_64"; \
        PIXI_SHA256="${PIXI_SHA256_X86_64}"; \
    elif [ "$ARCH" = "aarch64" ]; then \
        PIXI_ARCH="aarch64"; \
        PIXI_SHA256="${PIXI_SHA256_AARCH64}"; \
    else \
        echo "Unsupported architecture: $ARCH" >&2; \
        exit 1; \
    fi && \
    PIXI_TAR="pixi-${PIXI_ARCH}-unknown-linux-musl.tar.gz" && \
    curl -fsSL "https://github.com/prefix-dev/pixi/releases/download/v${PIXI_VER}/${PIXI_TAR}" -o "/tmp/${PIXI_TAR}" && \
    curl -fsSL "https://github.com/prefix-dev/pixi/releases/download/v${PIXI_VER}/${PIXI_TAR}.sha256" -o "/tmp/${PIXI_TAR}.sha256" && \
    (cd /tmp && sha256sum -c "${PIXI_TAR}.sha256") && \
    if [ "${PIXI_VER}" = "0.86.0" ]; then \
        echo "${PIXI_SHA256}  /tmp/${PIXI_TAR}" | sha256sum -c -; \
    fi && \
    tar -xzf "/tmp/${PIXI_TAR}" -C /tmp pixi && \
    install -m 0755 /tmp/pixi /usr/local/bin/pixi && \
    rm -f "/tmp/${PIXI_TAR}" "/tmp/${PIXI_TAR}.sha256" /tmp/pixi

USER vscode
ENV PATH="/home/vscode/.local/bin:/usr/local/bin:${PATH}"

WORKDIR /workspace
