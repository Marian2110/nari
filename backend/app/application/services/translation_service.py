"""
Azure Translator Service - For RAG query translation (unified)
"""
import asyncio
import logging
from enum import Enum
from typing import Dict, Any

import aiohttp

logger = logging.getLogger(__name__)


class TargetLanguage(Enum):
    ROMANIAN = "ro"
    ENGLISH = "en"


class AzureTranslationService:
    """
    Azure Translator Service for translating queries before vector search
    """

    def __init__(self,
                 translator_key: str,
                 translator_endpoint: str,
                 translator_region: str,
                 target_language: TargetLanguage = TargetLanguage.ROMANIAN):
        """
        Initialize Azure Translator Service

        Args:
            translator_key: Azure Translator resource key
            translator_endpoint: Azure Translator endpoint URL
            translator_region: Azure region (e.g., 'westeurope')
            target_language: Target language for vector store (default: Romanian)
        """
        self.translator_key = translator_key
        self.translator_endpoint = translator_endpoint
        self.translator_region = translator_region
        self.target_language = target_language

        # API settings
        self.api_version = "3.0"
        self.timeout_seconds = 10.0

        # Use configured endpoint (should be custom resource endpoint for full functionality)
        # Strip trailing slash and ensure proper format
        self.base_endpoint = translator_endpoint.rstrip('/')

        # Check if it's the old global endpoint (warn but still use it for text translation)
        if "api.cognitive.microsofttranslator.com" in self.base_endpoint:
            logger.warning("Using global Translator endpoint - document translation will not be available")
            logger.warning(
                "For full functionality, use custom resource endpoint: https://YOUR-RESOURCE.cognitiveservices.azure.com/")

        logger.info(f"Translation: Initialized with target language: {target_language.value}")

    async def translate_query_if_needed(self, query: str, detected_language: str) -> Dict[str, Any]:
        """
        Translate query to target language if needed (using pre-detected language)
        """
        if not query or not query.strip():
            return {
                'original_query': query,
                'detected_language': detected_language,
                'translated_query': query,
                'translation_needed': False,
                'translation_confidence': 0.0,
                'error': None
            }

        try:
            logger.debug(
                f"Translation: Processing query with detected language '{detected_language}': '{query[:50]}...'")

            # Map FastText language codes to our enum
            lang_mapping = {
                'romanian': 'ro',
                'ro': 'ro',
                'english': 'en',
                'en': 'en',
                'mixed': 'mixed',
                'unknown': 'unknown'
            }

            normalized_lang = lang_mapping.get(detected_language.lower(), detected_language.lower())

            # Step 1: Check if translation is needed
            if normalized_lang == self.target_language.value:
                logger.debug("Translation: Query already in target language, no translation needed")
                return {
                    'original_query': query,
                    'detected_language': detected_language,
                    'translated_query': query,
                    'translation_needed': False,
                    'translation_confidence': 1.0,
                    'error': None
                }

            # Step 2: Translate query to target language
            if normalized_lang in ['en', 'ro']:
                translation_result = await self._translate_text(query, normalized_lang, self.target_language.value)
            else:
                logger.debug(
                    f"Translation: Unsupported/mixed language '{detected_language}', attempting auto-detect translation")
                translation_result = await self._translate_text_auto_detect(query, self.target_language.value)

            if translation_result['success']:
                logger.debug(
                    f"Translation: Successfully translated '{query[:30]}...' -> '{translation_result['translated_text'][:30]}...'")
                return {
                    'original_query': query,
                    'detected_language': detected_language,
                    'translated_query': translation_result['translated_text'],
                    'translation_needed': True,
                    'translation_confidence': translation_result.get('confidence', 0.9),
                    'error': None
                }
            else:
                logger.warning(
                    f"Translation: Failed to translate query: {translation_result.get('error', 'Unknown error')}")
                return {
                    'original_query': query,
                    'detected_language': detected_language,
                    'translated_query': query,
                    'translation_needed': False,
                    'translation_confidence': 0.0,
                    'error': translation_result.get('error')
                }

        except Exception as e:
            logger.error(f"Translation: Error processing query: {str(e)}")
            return {
                'original_query': query,
                'detected_language': detected_language,
                'translated_query': query,
                'translation_needed': False,
                'translation_confidence': 0.0,
                'error': str(e)
            }

    async def _translate_text(self, text: str, from_lang: str, to_lang: str) -> Dict[str, Any]:
        url = f"{self.base_endpoint}/translator/text/v3.0/translate"
        params = {
            'api-version': self.api_version,
            'from': from_lang,
            'to': to_lang
        }
        headers = {
            'Ocp-Apim-Subscription-Key': self.translator_key,
            'Ocp-Apim-Subscription-Region': self.translator_region,
            'Content-type': 'application/json'
        }
        body = [{'text': text}]

        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout_seconds)) as session:
                async with session.post(url, params=params, headers=headers, json=body) as response:
                    if response.status == 200:
                        result = await response.json()
                        if result and len(result) > 0:
                            translations = result[0].get('translations', [])
                            if translations and len(translations) > 0:
                                translated_text = translations[0].get('text', text)
                                confidence = 0.9
                                return {
                                    'success': True,
                                    'translated_text': translated_text,
                                    'confidence': confidence,
                                    'from_lang': from_lang,
                                    'to_lang': to_lang,
                                    'error': None
                                }
                            else:
                                return {
                                    'success': False,
                                    'translated_text': text,
                                    'confidence': 0.0,
                                    'error': 'No translations in response'
                                }
                        else:
                            return {
                                'success': False,
                                'translated_text': text,
                                'confidence': 0.0,
                                'error': 'Empty response from API'
                            }
                    else:
                        error_text = await response.text()
                        logger.warning(
                            f"Translation: Translation failed with status {response.status}: {error_text}")
                        return {
                            'success': False,
                            'translated_text': text,
                            'confidence': 0.0,
                            'error': f'HTTP {response.status}: {error_text}'
                        }

        except asyncio.TimeoutError:
            logger.warning("Translation: Translation timeout")
            return {
                'success': False,
                'translated_text': text,
                'confidence': 0.0,
                'error': 'Translation timeout'
            }
        except Exception as e:
            logger.error(f"Translation: Translation error: {str(e)}")
            return {
                'success': False,
                'translated_text': text,
                'confidence': 0.0,
                'error': str(e)
            }

    async def _translate_text_auto_detect(self, text: str, to_lang: str) -> Dict[str, Any]:
        url = f"{self.base_endpoint}/translator/text/v3.0/translate"
        params = {
            'api-version': self.api_version,
            'to': to_lang
        }
        headers = {
            'Ocp-Apim-Subscription-Key': self.translator_key,
            'Ocp-Apim-Subscription-Region': self.translator_region,
            'Content-type': 'application/json'
        }
        body = [{'text': text}]

        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout_seconds)) as session:
                async with session.post(url, params=params, headers=headers, json=body) as response:
                    if response.status == 200:
                        result = await response.json()
                        if result and len(result) > 0:
                            translations = result[0].get('translations', [])
                            detected_language = result[0].get('detectedLanguage', {})

                            if translations and len(translations) > 0:
                                translated_text = translations[0].get('text', text)
                                confidence = 0.9
                                detected_lang_code = detected_language.get('language', 'unknown')
                                detected_confidence = detected_language.get('score', 0.0)

                                logger.debug(
                                    f"Translation: Auto-detected source language: {detected_lang_code} "
                                    f"(confidence: {detected_confidence:.3f})")

                                if detected_lang_code == to_lang:
                                    logger.debug(
                                        f"Translation: Auto-detected language '{detected_lang_code}' "
                                        f"matches target '{to_lang}', no translation needed")
                                    return {
                                        'success': True,
                                        'translated_text': text,
                                        'confidence': 1.0,
                                        'from_lang': detected_lang_code,
                                        'to_lang': to_lang,
                                        'auto_detected': True,
                                        'detection_confidence': detected_confidence,
                                        'no_translation_needed': True,
                                        'error': None
                                    }

                                return {
                                    'success': True,
                                    'translated_text': translated_text,
                                    'confidence': confidence,
                                    'from_lang': detected_lang_code,
                                    'to_lang': to_lang,
                                    'auto_detected': True,
                                    'detection_confidence': detected_confidence,
                                    'error': None
                                }
                            else:
                                return {
                                    'success': False,
                                    'translated_text': text,
                                    'confidence': 0.0,
                                    'error': 'No translations in auto-detect response'
                                }
                        else:
                            return {
                                'success': False,
                                'translated_text': text,
                                'confidence': 0.0,
                                'error': 'Empty response from auto-detect API'
                            }
                    else:
                        error_text = await response.text()
                        logger.warning(
                            f"Translation: Auto-detect translation failed with status {response.status}: {error_text}")
                        return {
                            'success': False,
                            'translated_text': text,
                            'confidence': 0.0,
                            'error': f'HTTP {response.status}: {error_text}'
                        }

        except asyncio.TimeoutError:
            logger.warning("Translation: Auto-detect translation timeout")
            return {
                'success': False,
                'translated_text': text,
                'confidence': 0.0,
                'error': 'Auto-detect translation timeout'
            }
        except Exception as e:
            logger.error(f"Translation: Auto-detect translation error: {str(e)}")
            return {
                'success': False,
                'translated_text': text,
                'confidence': 0.0,
                'error': str(e)
            }

    def is_configured(self) -> bool:
        """Check if the translation service is properly configured"""
        return bool(
            self.translator_key and
            self.translator_endpoint and
            self.translator_region
        )
