"""
Language Detection V2 Service - FastText-based
"""
import logging
from enum import Enum
from pathlib import Path
from functools import lru_cache

logger = logging.getLogger(__name__)

class Language(Enum):
    ROMANIAN = "ro"
    ENGLISH = "en"
    MIXED = "mixed"
    UNKNOWN = "unknown"

class LanguageDetectionV2Service:
    """
    V2 Language detection using FastText - optimized for performance
    """
    
    def __init__(self, models_dir: str = "models"):
        self.models_dir = Path(models_dir)
        self.model_path = self.models_dir / "lid.176.bin"
        self.fasttext_model = None
        
        # Load model at initialization
        self._load_model()
        
    def _load_model(self):
        """Load FastText model at initialization"""
        try:
            import fasttext
            
            if not self.model_path.exists():
                raise FileNotFoundError(f"FastText model not found at {self.model_path}")
            
            logger.info(f"Loading FastText model from {self.model_path}")
            self.fasttext_model = fasttext.load_model(str(self.model_path))
            logger.info("FastText model loaded successfully")
            
        except ImportError:
            logger.error("fasttext package not installed. Install with: pip install fasttext")
            raise RuntimeError("fasttext package not available")
        except Exception as e:
            logger.error(f"Failed to load FastText model: {str(e)}")
            raise RuntimeError(f"Could not load FastText model: {str(e)}")
    
    @lru_cache(maxsize=1000)
    def _cached_detect(self, text_hash: str, text: str) -> str:
        """Internal cached detection method"""
        return self._detect_language_internal(text)
    
    def _detect_language_internal(self, text: str) -> str:
        """Internal method for actual language detection"""
        if not text or len(text.strip()) < 3:
            return Language.UNKNOWN.value
        
        if not self.fasttext_model:
            logger.error("FastText model not loaded")
            return Language.UNKNOWN.value
        
        try:
            # Clean text for FastText
            clean_text = text.replace('\n', ' ').strip()
            
            # Predict with FastText (get top 3 predictions)
            predictions = self.fasttext_model.predict(clean_text, k=3)
            languages, confidences = predictions
            
            if not languages or len(languages) == 0:
                return Language.UNKNOWN.value
            
            # Get primary prediction
            primary_lang = languages[0].replace('__label__', '')
            primary_conf = confidences[0]
            
            logger.info(f"V2 Language detection: '{text[:30]}...' -> {primary_lang} (confidence: {primary_conf:.3f})")
            
            return self._classify_language(primary_lang, primary_conf, languages)
            
        except Exception as e:
            logger.error(f"FastText detection failed: {str(e)}")
            return Language.UNKNOWN.value
    
    def _classify_language(self, primary_lang: str, primary_conf: float, languages: list) -> str:
        """Classify language based on confidence and predictions"""
        # Map to our language enum with confidence thresholds
        if primary_conf > 0.7:  # High confidence threshold
            if primary_lang == 'ro':
                return Language.ROMANIAN.value
            elif primary_lang == 'en':
                return Language.ENGLISH.value
        elif primary_conf > 0.4:  # Medium confidence - check for mixed
            # Check if we have both Romanian and English in top predictions
            lang_codes = [lang.replace('__label__', '') for lang in languages[:3]]
            
            if 'ro' in lang_codes and 'en' in lang_codes:
                return Language.MIXED.value
            elif primary_lang in ['ro', 'en']:
                return Language.ROMANIAN.value if primary_lang == 'ro' else Language.ENGLISH.value
        
        # Low confidence or unknown language
        return Language.UNKNOWN.value
    
    def detect_primary_language(self, text: str) -> str:
        """
        Detect primary language using FastText with caching
        """
        if not text or len(text.strip()) < 3:
            return Language.UNKNOWN.value
        
        # Use hash for caching to avoid memory issues with large texts
        text_hash = str(hash(text.strip()[:500]))  # Hash first 500 chars for cache key
        
        try:
            # Use cached detection for performance
            return self._cached_detect(text_hash, text)
        except Exception as e:
            logger.error(f"Language detection failed: {str(e)}")
            return Language.UNKNOWN.value
    
    def get_detailed_prediction(self, text: str, k: int = 5) -> dict:
        """
        Get detailed language predictions for debugging/analysis
        """
        if not self.fasttext_model:
            return {"error": "FastText model not loaded"}
        
        try:
            clean_text = text.replace('\n', ' ').strip()
            predictions = self.fasttext_model.predict(clean_text, k=k)
            languages, confidences = predictions
            
            results = []
            for lang, conf in zip(languages, confidences):
                lang_code = lang.replace('__label__', '')
                results.append({
                    "language": lang_code,
                    "confidence": float(conf)
                })
            
            return {
                "text": text[:100] + "..." if len(text) > 100 else text,
                "primary_detection": self.detect_primary_language(text),
                "all_predictions": results
            }
        
        except Exception as e:
            return {"error": str(e)}