FROM python:3.12-slim AS pillow-builder

COPY requirements-pillow.txt .
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev libjpeg-dev zlib1g-dev \
    && pip wheel --no-deps --wheel-dir /wheels -r requirements-pillow.txt

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    JOB_AGENT_COOKIE_SECURE=true \
    JOB_AGENT_DEV_RETURN_OTP=false \
    HOST=0.0.0.0 \
    PORT=8000

WORKDIR /app

# Tesseract reads scanned (image-only) PDF resumes. Without it, scanned
# resumes get a clear "upload a text PDF or DOCX" message instead.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY src ./src

RUN --mount=type=bind,from=pillow-builder,source=/wheels,target=/wheels \
    pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir /wheels/pillow-*.whl ".[docs]"

EXPOSE 8000

CMD ["sh", "-c", "if [ \"${SERVICE_MODE:-web}\" = \"worker\" ]; then exec python -m job_hunting_agent.worker; else exec python -m job_hunting_agent serve; fi"]
