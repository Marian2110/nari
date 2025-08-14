#!/bin/bash
echo "🚀 Starting Narada Backend..."

echo "🔧 Verifying database tables..."
python create_tables.py

if [ $? -eq 0 ]; then
    echo "✅ Database tables verified successfully!"
else
    echo "❌ Failed to verify database tables!"
    exit 1
fi

echo "🌟 Starting FastAPI application..."
uvicorn main:app --host 0.0.0.0 --port 8080
