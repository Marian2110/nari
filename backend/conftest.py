import glob
import os
from pathlib import Path

import pytest


@pytest.fixture(scope="session", autouse=True)
def cleanup_temp_files():
    """
    Automatically clean up temporary .docx files after all tests are completed.
    This fixture runs once per test session and cleans up at the end.
    """
    # This runs before all tests
    yield

    # This runs after all tests are completed
    project_root = Path(__file__).parent
    # Search recursively for .docx files, excluding .venv
    temp_docx_files = glob.glob(str(project_root / "**/*.docx"), recursive=True)

    # Only delete .docx files that are likely test artifacts
    # (exclude files in .venv and other system directories)
    for file_path in temp_docx_files:
        file_name = os.path.basename(file_path)
        # Skip files in .venv or site-packages
        if ".venv" in file_path or "site-packages" in file_path:
            continue

        # Clean up test files (you can adjust this pattern as needed)
        if any(pattern in file_name.lower() for pattern in ['test', 'fail', 'success', 'temp']):
            try:
                os.remove(file_path)
                print(f"Cleaned up temporary file: {file_path}")
            except OSError as e:
                print(f"Error: Could not remove {file_path}: {e}")


# Helper function to clean up DOCX files after individual tests
def cleanup_docx_files():
    """
    Clean up DOCX files in the tests directory.
    Can be called at the end of individual tests.
    """
    project_root = Path(__file__).parent
    tests_dir = project_root / "tests"
    
    # Find all DOCX files in tests directory
    docx_files = glob.glob(str(tests_dir / "**/*.docx"), recursive=True)
    
    for file_path in docx_files:
        file_name = os.path.basename(file_path)
        # Clean up test files with specific patterns
        if any(pattern in file_name.lower() for pattern in ['test', 'fail', 'success', 'temp']):
            try:
                os.remove(file_path)
                print(f"Cleaned up test file: {file_path}")
            except OSError as e:
                print(f"Error: Could not remove {file_path}: {e}")


# Optional: Add a manual cleanup function that can be called if needed
def cleanup_all_temp_docx():
    """
    Manual cleanup function to remove all temporary .docx files.
    Can be called explicitly if needed.
    """
    project_root = Path(__file__).parent
    pattern = str(project_root / "**/*.docx")

    for file_path in glob.glob(pattern, recursive=True):
        # Skip files in .venv and other system directories
        if ".venv" not in file_path and "site-packages" not in file_path:
            try:
                os.remove(file_path)
                print(f"Removed: {file_path}")
            except OSError as e:
                print(f"Error removing {file_path}: {e}")
