# 1. Official base image: Debian Linux with Python 3.12 already installed
FROM python:3.12-slim

# 2. Environment variables
#    PORT              - port the Flask app listens on (read in app.py)
#    RUNNING_IN_DOCKER - lets the app show "running in Docker" on the page
#    PYTHONUNBUFFERED  - print logs immediately (visible with "docker logs")
ENV PORT=5000 \
    RUNNING_IN_DOCKER=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# 3. Working directory inside the container (all next commands run here)
WORKDIR /app

# 4. System package: a bold font for the meme text
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# 5. Python dependencies (copied first, so Docker can cache this layer)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 6. Copy the rest of the project into the container
COPY . .

# 7. Document which port the app uses
EXPOSE 5000

# 8. Command that runs when the container starts
CMD ["python", "app.py"]
