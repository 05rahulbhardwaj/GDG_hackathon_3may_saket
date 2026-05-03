FROM python:3.11-slim

# Install system dependencies (OpenCV + ffmpeg)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1-mesa-glx libglib2.0-0 ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy model files
COPY best.pt .
COPY yolov8n-pose.pt .

# Copy backend
COPY webapp/backend/ ./backend/

# Copy frontend build into backend static folder
COPY webapp/frontend/dist/ ./backend/static/

# Install Python dependencies
RUN pip install --no-cache-dir \
    flask flask-cors ultralytics opencv-python-headless numpy tqdm requests gunicorn

# Set environment variables
ENV PORT=8080
ENV PYTHONUNBUFFERED=1

WORKDIR /app/backend

EXPOSE 8080

# Use gunicorn for production with extended timeout for video processing
CMD exec gunicorn --bind :$PORT --workers 1 --threads 4 --timeout 600 app:app
