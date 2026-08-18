FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 IPCOMPASS_DATA_DIR=/data
WORKDIR /app

COPY pyproject.toml README.md ./
COPY app ./app
COPY static ./static
COPY data/seed.json data/evaluation_60.json ./data/
RUN pip install --no-cache-dir .

VOLUME ["/data"]
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
