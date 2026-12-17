FROM ghcr.io/astral-sh/uv:python3.13-trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg tesseract-ocr tesseract-ocr-hin tesseract-ocr-tel tesseract-ocr-tam tesseract-ocr-kan tesseract-ocr-mal tesseract-ocr-mar tesseract-ocr-guj tesseract-ocr-ben tesseract-ocr-pan tesseract-ocr-ori && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
COPY contracts contracts
COPY ears ears
COPY brain brain
COPY family family
RUN uv sync --frozen --no-dev
RUN useradd --create-home app && mkdir /data && chown app /data
USER app
ENV PATH="/app/.venv/bin:$PATH" SQLITE_PATH=/data/beta-mode.db
EXPOSE 4128
CMD ["uvicorn", "beta_family.app:app", "--host", "0.0.0.0", "--port", "4128", "--proxy-headers", "--forwarded-allow-ips", "*"]
