FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN useradd --create-home appuser

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=appuser:appuser . .

RUN chmod +x entrypoint.sh && mkdir -p staticfiles && chown appuser:appuser staticfiles

USER appuser

EXPOSE 8000

ENTRYPOINT ["./entrypoint.sh"]
