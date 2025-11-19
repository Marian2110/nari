# ==============================================
# PRODUCTION VERSION: Clean build without local certificates
# For local development, use Dockerfile.local instead
# ==============================================

# Base image
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# ---------------------------
# Install system dependencies
# ---------------------------
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    python3-dev \
    libpq-dev \
    libffi-dev \
    libssl-dev \
    libgl1-mesa-dri \
    libgl1-mesa-dev \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    ffmpeg \
    libfontconfig1 \
    libxrender1 \
    && rm -rf /var/lib/apt/lists/*

# ---------------------------
# Copy and install dependencies
# ---------------------------
COPY requirements.txt .

# Upgrade pip for modern package support
RUN pip install --upgrade pip

# Install Python packages
RUN pip install --no-cache-dir -r requirements.txt

# ---------------------------
# Copy application code
# ---------------------------
COPY ./app /app/app
COPY ./main.py /app/main.py
COPY ./create_tables.py /app/create_tables.py
COPY ./setup_fasttext.py /app/setup_fasttext.py
COPY ./start.sh /app/start.sh

# Make start script executable
RUN chmod +x /app/start.sh

# Expose application port
EXPOSE 8080

# ---------------------------
# Start command
# ---------------------------
CMD ["/app/start.sh"]

