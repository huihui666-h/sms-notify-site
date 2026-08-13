FROM python:3.12-slim

WORKDIR /app
COPY site_app.py /app/site_app.py

ENV PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=7860 \
    LAUNCH_ENABLED=0

EXPOSE 7860
CMD ["python", "site_app.py"]
