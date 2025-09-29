"""
FastText Model Setup Script
Downloads and validates FastText language detection model
"""
import os
import sys
import logging
import urllib.request
from pathlib import Path

# Setup basic logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

def download_fasttext_model():
    """Download FastText language detection model"""
    models_dir = Path("models")
    model_filename = "lid.176.bin"
    model_path = models_dir / model_filename
    model_url = "https://dl.fbaipublicfiles.com/fasttext/supervised-models/lid.176.bin"
    
    # Check if model already exists
    if model_path.exists():
        logger.info(f"FastText model already exists at {model_path}")
        return validate_model(model_path)
    
    try:
        # Create models directory
        models_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Created models directory: {models_dir}")
        
        logger.info(f"Downloading FastText model from {model_url}")
        logger.info("This may take a few minutes (model size: ~126MB)...")
        
        # Download with progress
        def progress_hook(block_num, block_size, total_size):
            if total_size > 0:
                percent = min(100, (block_num * block_size * 100) // total_size)
                if block_num % 500 == 0:  # Log every ~500 blocks
                    logger.info(f"Download progress: {percent}%")
        
        urllib.request.urlretrieve(
            model_url, 
            model_path,
            reporthook=progress_hook
        )
        
        logger.info(f"FastText model downloaded successfully to {model_path}")
        return validate_model(model_path)
        
    except Exception as e:
        logger.error(f"Failed to download FastText model: {str(e)}")
        return False

def validate_model(model_path):
    """Validate that the FastText model works"""
    try:
        import fasttext
        
        logger.info(f"Loading and validating FastText model from {model_path}")
        model = fasttext.load_model(str(model_path))

        test_texts = ["Hello world", "Salut, cum este vremea în București?"]

        for text in test_texts:
            predictions = model.predict(text, k=2)
            languages, confidences = predictions
            
            if languages and len(languages) > 0:
                lang = languages[0].replace('__label__', '')
                conf = confidences[0]
                logger.info(f"Test '{text}' -> {lang} (confidence: {conf:.3f})")
            else:
                logger.error(f"No prediction for test text: {text}")
                return False
        
        logger.info("FastText model validation successful!")
        return True
        
    except ImportError:
        logger.error("fasttext package not installed!")
        logger.error("Install with: pip install fasttext")
        return False
    except Exception as e:
        logger.error(f"FastText model validation failed: {str(e)}")
        return False

def main():
    """Main setup function"""
    logger.info("=== FastText Model Setup ===")
    
    success = download_fasttext_model()
    
    if success:
        logger.info("✅ FastText model setup completed successfully!")
        return 0
    else:
        logger.error("❌ FastText model setup failed!")
        return 1

if __name__ == "__main__":
    sys.exit(main())