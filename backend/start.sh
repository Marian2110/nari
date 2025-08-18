#!/bin/bash
echo "🚀 Starting Narada Backend..."

echo "🎯 Testing GPU availability for OCR acceleration..."
python test_gpu.py
GPU_EXIT_CODE=$?

if [ $GPU_EXIT_CODE -eq 0 ]; then
    echo "✅ GPU tests passed! OCR will be accelerated."
else
    echo "⚠️  GPU tests failed. OCR will run on CPU (slower but functional)."
fi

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
