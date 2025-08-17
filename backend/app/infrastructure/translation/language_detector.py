"""
Language Detection Service - Single Responsibility Principle.
Handles only language detection logic.
"""
import logging
from typing import Dict

from app.domain.interfaces.translation_interfaces import ILanguageDetector, Language
from app.domain.config.cross_lingual_config import LanguageIndicators

logger = logging.getLogger(__name__)


class RuleBasedLanguageDetector(ILanguageDetector):
    """
    Rule-based language detector for Romanian vs English.
    Implements Single Responsibility Principle - only detects language.
    """

    def __init__(self):
        """Initialize the language detector with predefined indicators."""
        self.romanian_indicators = LanguageIndicators.ROMANIAN_INDICATORS
        self.english_indicators = LanguageIndicators.ENGLISH_INDICATORS
        self.thresholds = LanguageIndicators.DETECTION_THRESHOLDS
        
        logger.info("✅ RuleBasedLanguageDetector initialized")

    def detect_language(self, text: str) -> Language:
        """
        Detect the primary language of a text using rule-based approach.
        
        Args:
            text: The input text to analyze
            
        Returns:
            Language: The detected language (RO, EN, MIXED, UNKNOWN)
        """
        if not text or not text.strip():
            return Language.UNKNOWN

        # Normalize text for analysis
        text_lower = text.lower()
        words = text_lower.split()
        
        if not words:
            return Language.UNKNOWN

        # Calculate language scores
        language_scores = self._calculate_language_scores(words)
        
        # Apply detection rules
        detected_language = self._apply_detection_rules(language_scores, len(words))
        
        logger.debug(
            f"Language detection: '{text[:30]}...' -> {detected_language.value} "
            f"(RO: {language_scores['romanian']:.2f}, EN: {language_scores['english']:.2f})"
        )
        
        return detected_language

    def _calculate_language_scores(self, words: list) -> Dict[str, float]:
        """Calculate normalized language scores for the given words with disambiguation."""
        romanian_score = 0
        english_score = 0
        total_words = len(words)
        
        # Ambiguous words that exist in both languages
        ambiguous_words = {'in'}
        
        for word in words:
            # Handle ambiguous words with context
            if word in ambiguous_words:
                # Count "in" as Romanian if there are other Romanian indicators
                if word == 'in' and any(w in self.romanian_indicators and w not in ambiguous_words for w in words):
                    romanian_score += 1
                elif word in self.english_indicators:
                    english_score += 0.5  # Reduced weight for ambiguous words
            elif word in self.romanian_indicators:
                romanian_score += 1
            elif word in self.english_indicators:
                english_score += 1
        
        return {
            'romanian': romanian_score / total_words,
            'english': english_score / total_words
        }

    def _apply_detection_rules(self, scores: Dict[str, float], total_words: int) -> Language:
        """Apply language detection rules based on calculated scores."""
        ro_ratio = scores['romanian']
        en_ratio = scores['english']
        
        strong_threshold = self.thresholds['strong_language_ratio']
        dominance_factor = self.thresholds['dominance_factor']
        mixed_threshold = self.thresholds['mixed_language_min_ratio']

        # Strong Romanian detection
        if ro_ratio > strong_threshold and ro_ratio > en_ratio * dominance_factor:
            return Language.ROMANIAN
        
        # Strong English detection
        if en_ratio > strong_threshold and en_ratio > ro_ratio * dominance_factor:
            return Language.ENGLISH
        
        # Mixed language detection
        if ro_ratio > mixed_threshold and en_ratio > mixed_threshold:
            return Language.MIXED
        
        # Default to unknown
        return Language.UNKNOWN
