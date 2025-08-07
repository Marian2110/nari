# Start with an official Python runtime as a parent image
FROM python:3.11-slim

# Set the working directory in the container
WORKDIR /app

# Copy the dependencies file to the working directory
COPY requirements.txt .

# Install any needed packages specified in requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Set environment variable to disable ChromaDB telemetry
ENV ANONYMIZED_TELEMETRY=False

# Copy the rest of the application's code to the working directory
COPY ./app /app/app
COPY ./main.py /app/main.py

# Expose port 8080 to the outside world
EXPOSE 8080

# Command to run the application
# Use 0.0.0.0 to make it accessible from outside the container
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]

