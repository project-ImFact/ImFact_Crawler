FROM mcr.microsoft.com/playwright/python:v1.55.0-jammy

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    AWS_REGION=ap-northeast-2 \
    S3_BUCKET=imfact-news \
    PYTHONPATH=/app

COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY . .

RUN playwright install --with-deps chromium

RUN chown -R pwuser:pwuser /app
USER pwuser

CMD ["python", "parser_main.py"]
