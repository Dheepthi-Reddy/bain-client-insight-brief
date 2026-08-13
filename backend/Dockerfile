FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/

EXPOSE 8000

# Shell form (not the usual JSON-array CMD) so $PORT actually expands --
# Render assigns each web service a dynamic port via the PORT env var
# and routes traffic to whatever the container binds to, not to 8000.
# Falls back to 8000 for docker-compose / local `docker run`, where
# PORT is unset.
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
