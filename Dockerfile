# ─────────────────────────────────────────────────────────────
# AutoPeptideML Docker Image
# Multi-stage build: keeps the final image lean
# ─────────────────────────────────────────────────────────────

# ── Stage 1: builder ─────────────────────────────────────────
FROM python:3.11-slim AS builder

WORKDIR /build

# System deps needed to compile some Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        curl \
        git \
        wget \
    && rm -rf /var/lib/apt/lists/*

# Upgrade pip + install wheel first for faster builds
RUN pip install --upgrade pip wheel

# Core AutoPeptideML + common optional fingerprint deps
# (torch CPU-only to keep image manageable; swap index URL for GPU)
RUN pip install --no-cache-dir \
        autopeptideml \
        rdkit \
        mapchiral \
        smilesPE \
        onnx \
        skl2onnx \
        onnxmltools \
        torch --index-url https://download.pytorch.org/whl/cpu \
        transformers \
        quarto


# ── Stage 2: runtime ─────────────────────────────────────────
FROM python:3.11-slim AS runtime

LABEL maintainer="your-email@example.com" \
      description="AutoPeptideML – trustworthy peptide bioactivity ML" \
      version="2.0"

WORKDIR /workspace

# Runtime system libraries (EMBOSS for Needleman-Wunsch, mmseqs2)
RUN apt-get update && apt-get install -y --no-install-recommends \
        emboss \
        curl \
        wget \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Install MMSeqs2 (AVX2 static build – fastest)
RUN wget -q https://mmseqs.com/latest/mmseqs-linux-avx2.tar.gz \
    && tar xzf mmseqs-linux-avx2.tar.gz \
    && mv mmseqs/bin/mmseqs /usr/local/bin/mmseqs \
    && rm -rf mmseqs mmseqs-linux-avx2.tar.gz

# Copy installed Python packages from builder stage
COPY --from=builder /usr/local/lib/python3.11 /usr/local/lib/python3.11
COPY --from=builder /usr/local/bin            /usr/local/bin

# Copy our CLI wrapper
COPY apml_cli.py /usr/local/bin/apml
RUN chmod +x /usr/local/bin/apml

# Persistent volume mount points
VOLUME ["/workspace/data", "/workspace/output", "/workspace/models"]

# Default environment
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    APML_OUTPUT=/workspace/output

# Expose nothing (CLI tool) – kept here as a reminder for future REST wrappers
# EXPOSE 8080

# Health check: verify the package is importable
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD python -c "import autopeptideml; print('OK')" || exit 1

# Default: drop into the CLI
ENTRYPOINT ["python", "/usr/local/bin/apml"]
CMD ["--help"]