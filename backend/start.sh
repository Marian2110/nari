#!/bin/bash
echo "Starting Narada Backend..."

echo "Setting up FastText model..."
python setup_fasttext.py

if [ $? -eq 0 ]; then
    echo "FastText model setup completed successfully!"
else
    echo "Failed to setup FastText model!"
    exit 1
fi

echo "Verifying database tables..."
python create_tables.py

if [ $? -eq 0 ]; then
    echo "Database tables verified successfully!"
else
    echo "Failed to verify database tables!"
    exit 1
fi

echo "Starting FastAPI application..."
mdatcu@CE-MNQ9L2TNX5 backend % uvicorn main:app --host 0.0.0.0 --port 8080 \
  --workers 5 \
  --timeout-keep-alive 300 \
  --limit-max-requests 1000 \
  --limit-concurrency 100 \
  --backlog 2048