FROM python:3.13-alpine

WORKDIR /app

COPY app.py /app/app.py
COPY energy_service.py /app/energy_service.py

RUN addgroup -S app \
    && adduser -S -G app app \
    && chown -R app:app /app

USER app

EXPOSE 8080

CMD ["python3", "/app/app.py"]
