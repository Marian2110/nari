"""Helper functions for document operations"""
import asyncio
import os
import shutil
from io import BytesIO
from pathlib import Path

from fastapi import UploadFile


def create_temp_directory() -> str:
    """Create temporary directory for document uploads"""
    temp_dir = "data/temp_documents"
    os.makedirs(temp_dir, exist_ok=True)
    return temp_dir


def save_uploaded_file(file: UploadFile, temp_dir: str) -> str:
    """Save uploaded file to temporary directory"""
    file_path = os.path.join(temp_dir, file.filename)
    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    return file_path


def cleanup_temp_file(file_path: str) -> None:
    """Remove temporary file if it exists"""
    if os.path.exists(file_path):
        os.remove(file_path)


async def get_cache_size_async(cache_dir_path) -> dict:
    """Async function to calculate cache directory size without blocking"""

    def calculate_size_sync(path):
        """Synchronous calculation function to run in thread pool"""
        try:
            cache_dir = Path(path)
            if not cache_dir.exists():
                return {"path": str(cache_dir), "size_mb": 0, "file_count": 0}

            total_size = 0
            file_count = 0

            # Use os.walk for better performance on large directories
            for root, _dirs, files in os.walk(cache_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    try:
                        total_size += os.path.getsize(file_path)
                        file_count += 1
                    except (OSError, IOError):
                        # Skip files that can't be accessed
                        continue

            return {
                "path": str(cache_dir),
                "size_mb": round(total_size / (1024 * 1024), 2),
                "file_count": file_count
            }
        except Exception as e:
            return {"path": str(cache_dir_path), "size_mb": 0, "file_count": 0, "error": str(e)}

    # Run the calculation in a thread pool to avoid blocking
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, calculate_size_sync, cache_dir_path)
    return result


class MockUploadFile:
    """Mock UploadFile object for background processing"""

    def __init__(self, filename: str, content: bytes, size: int):
        self.filename = filename
        self.size = size
        self._content = content

    @property
    def file(self):
        return BytesIO(self._content)
