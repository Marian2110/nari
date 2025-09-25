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
uvicorn main:app --host 0.0.0.0 --port 8080
