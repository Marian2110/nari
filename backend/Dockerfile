# Multi-stage build to reduce final image size
FROM nvidia/cuda:12.1.1-cudnn8-runtime-ubuntu22.04 as base

# Set environment variables to avoid interactive prompts
ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=Europe/Bucharest
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1
ENV PIP_DISABLE_PIP_VERSION_CHECK=1

# Install Python 3.11 and minimal system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    software-properties-common \
    && add-apt-repository ppa:deadsnakes/ppa \
    && apt-get update && apt-get install -y --no-install-recommends \
    python3.11 \
    python3.11-venv \
    python3.11-dev \
    python3-pip \
    gcc \
    g++ \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    libgomp1 \
    ffmpeg \
    libfontconfig1 \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-ron \
    libtesseract-dev \
    pkg-config \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

# Set Python 3.11 as default
RUN update-alternatives --install /usr/bin/python3 python3 /usr/bin/python3.11 1 \
    && update-alternatives --install /usr/bin/python python /usr/bin/python3.11 1

# Set the working directory in the container
WORKDIR /app

# Create and activate virtual environment (conforming with user's rule)
RUN python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy the dependencies file to the working directory
COPY requirements.txt .

# Install PyTorch with CUDA support first (specific versions to reduce conflicts)
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cu121 \
    torch==2.1.2+cu121 \
    torchvision==0.16.2+cu121 \
    torchaudio==2.1.2+cu121 \
    && pip cache purge

# Install core packages in smaller batches to manage memory
RUN pip install --no-cache-dir \
    fastapi==0.115.9 \
    uvicorn==0.30.1 \
    pydantic==2.8.2 \
    sqlalchemy==2.0.31 \
    psycopg2-binary==2.9.9 \
    redis==5.0.1 \
    && pip cache purge

# Install AI/ML packages
RUN pip install --no-cache-dir \
    openai==1.35.13 \
    langchain==0.2.7 \
    langchain-community==0.2.7 \
    langchain-openai==0.1.17 \
    transformers==4.47.1 \
    sentence-transformers==3.0.1 \
    && pip cache purge

# Install document processing packages
RUN pip install --no-cache-dir \
    docling==2.44.0 \
    easyocr==1.7.1 \
    unstructured==0.14.9 \
    pypdf==4.2.0 \
    python-docx==1.1.2 \
    && pip cache purge

# Install remaining packages
RUN pip install --no-cache-dir \
    pgvector==0.2.5 \
    azure-storage-blob==12.20.0 \
    python-multipart==0.0.6 \
    python-dotenv==1.0.1 \
    httpx==0.27.0 \
    pillow==11.3.0 \
    psutil==5.9.8 \
    pdf2image==1.17.0 \
    pytesseract==0.3.10 \
    docx2txt==0.8 \
    pdfminer.six==20250506 \
    pillow-heif==1.1.0 \
    matplotlib==3.10.5 \
    opencv-python==4.8.1.78 \
    layoutparser==0.3.4 \
    azure-core~=1.35.0 \
    && pip cache purge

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

