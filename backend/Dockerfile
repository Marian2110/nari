# HACKATHON VERSION: Optimized for fast deployment with CPU-only processing
# GPU VERSION available for future deployment to westus3 region with GPU workload profiles
# For GPU support, replace with: nvidia/cuda:12.1.1-cudnn8-runtime-ubuntu22.04 and add CUDA dependencies

# Start with an official Python runtime as a parent image
FROM python:3.11-slim

# Set the working directory in the container
WORKDIR /app

# Install system dependencies needed for building Python packages and graphics libraries
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    python3-dev \
    libgl1-mesa-dri \
    libgl1-mesa-dev \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    ffmpeg \
    libsm6 \
    libxext6 \
    libfontconfig1 \
    libxrender1 \
    && rm -rf /var/lib/apt/lists/*

# Copy the dependencies file to the working directory
COPY requirements.txt .

# Install any needed packages specified in requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Set environment variable to disable ChromaDB telemetry
ENV ANONYMIZED_TELEMETRY=False

# Copy the rest of the application's code to the working directory
COPY ./app /app/app
COPY ./main.py /app/main.py
COPY ./create_tables.py /app/create_tables.py
COPY ./start.sh /app/start.sh

# Make start script executable
RUN chmod +x /app/start.sh

# Expose port 8080 to the outside world
EXPOSE 8080

# Command to run the startup script
CMD ["/app/start.sh"]

# GPU DEPLOYMENT NOTES:
# To enable GPU support for document OCR acceleration:
# 1. Replace base image with: nvidia/cuda:12.1.1-cudnn8-runtime-ubuntu22.04
# 2. Add PyTorch CUDA dependencies: torch==2.1.2+cu121 torchvision==0.16.2+cu121 torchaudio==2.1.2+cu121
# 3. Deploy to westus3 region with GPU workload profiles in Azure Container Apps
# 4. Set environment variables: NVIDIA_VISIBLE_DEVICES=all, CUDA_VISIBLE_DEVICES=0
