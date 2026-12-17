FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 DROPSIGNAL_DB=/app/runtime/dropsignal.db
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir /app/runtime && useradd --create-home appuser && chown -R appuser /app
USER appuser
EXPOSE 8000
CMD ["python","run.py","--host","0.0.0.0"]
