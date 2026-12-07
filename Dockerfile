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

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir ".[docs]"

EXPOSE 8000

CMD ["sh", "-c", "if [ \"${SERVICE_MODE:-web}\" = \"worker\" ]; then exec python -m job_hunting_agent.worker; else exec python -m job_hunting_agent serve; fi"]
