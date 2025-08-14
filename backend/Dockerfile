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

