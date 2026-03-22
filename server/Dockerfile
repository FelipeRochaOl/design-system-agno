# ── Build from project root: ────────────────────────────────────────────────
#   docker build -f server/Dockerfile -t design-system-server .
# ── Run: ─────────────────────────────────────────────────────────────────────
#   docker run -e GROQ_API_KEY=... -p 7777:7777 design-system-server

# Official Playwright Python image — Chromium + all system deps pre-installed,
# no apt-get needed (avoids GPG clock-skew issues on Docker Desktop).
FROM mcr.microsoft.com/playwright/python:v1.49.0-jammy

# Point playwright to the browsers already bundled in the base image
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

# Disable uv Python downloads (use system Python) and disable the cache
# to avoid "no space left on device" during the build
ENV UV_PYTHON_PREFERENCE=only-system
ENV UV_NO_CACHE=1

# Copy the full project so server/ can import root downloader.py and prompt/
WORKDIR /app
COPY . /app

# Install uv via pip
RUN pip install --no-cache-dir uv

# Create venv with system Python and install dependencies
# Chromium is already present in the base image — no need to reinstall it
WORKDIR /app/server
RUN uv venv /opt/venv && \
    uv pip install --python /opt/venv/bin/python -r requirements.txt

# Create exports directory
RUN mkdir -p /app/server/exports

ENV PORT=7777
ENV PATH="/opt/venv/bin:$PATH"
EXPOSE 7777

CMD ["/opt/venv/bin/uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7777"]
