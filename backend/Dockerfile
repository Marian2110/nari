# Start with NVIDIA CUDA runtime for GPU support
FROM nvidia/cuda:12.1.1-cudnn8-devel-ubuntu22.04

# Set environment variables to avoid interactive prompts
ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=Europe/Bucharest
ENV PYTHONUNBUFFERED=1

# Install Python 3.11
RUN apt-get update && apt-get install -y \
    software-properties-common \
    && add-apt-repository ppa:deadsnakes/ppa \
    && apt-get update \
    && apt-get install -y \
    python3.11 \
    python3.11-venv \
    python3.11-dev \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

# Set Python 3.11 as default
RUN update-alternatives --install /usr/bin/python3 python3 /usr/bin/python3.11 1 \
    && update-alternatives --install /usr/bin/python python /usr/bin/python3.11 1

# Set the working directory in the container
WORKDIR /app

# Create and activate virtual environment (conforming with user's rule)
RUN python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Install system dependencies needed for building Python packages, graphics libraries, and OCR
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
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
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-ron \
    libtesseract-dev \
    libhdf5-dev \
    pkg-config \
    wget \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy the dependencies file to the working directory
COPY requirements.txt .

# Install PyTorch with CUDA support first (overrides CPU version from requirements.txt)
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cu121 \
    torch==2.1.2+cu121 \
    torchvision==0.16.2+cu121 \
    torchaudio==2.1.2+cu121

# Install remaining packages specified in requirements.txt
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

