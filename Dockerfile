# Local AI OCR - Docker API Server
# Multi-stage build for smaller image
# Compatible with Study Agent - replaces Landing-AI OCR

FROM python:3.11-slim as builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy and install Python dependencies
COPY api/requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# ============== Production Stage ==============
FROM python:3.11-slim

WORKDIR /app

# Install runtime dependencies for PyMuPDF
RUN apt-get update && apt-get install -y --no-install-recommends \
    libmupdf-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy Python packages from builder
COPY --from=builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH

# Copy application code
COPY api/api_server.py .

# Create directories for extracted images
RUN mkdir -p /app/extracted_images

# Environment variables
ENV OLLAMA_HOST=http://ollama:11434
ENV OCR_MODEL=minicpm-v:8b
ENV MAX_FILE_SIZE=52428800
ENV EXTRACTED_IMAGES_DIR=/app/extracted_images
ENV API_BASE_URL=http://localhost:8001
ENV PYTHONUNBUFFERED=1

# Expose port
EXPOSE 8001

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8001/health || exit 1

# Run server
CMD ["uvicorn", "api_server:app", "--host", "0.0.0.0", "--port", "8001"]
