"""
Azure OpenAI Translation Service - Single Responsibility Principle.
Handles only the translation logic using Azure OpenAI.
"""
import logging
import asyncio
from typing import Optional
from openai import AzureOpenAI

from app.domain.interfaces.translation_interfaces import ITranslator, Language, TranslationResult
from app.domain.config.cross_lingual_config import TranslationConfiguration, EducationalContext
from app.core.config import settings

logger = logging.getLogger(__name__)


class AzureOpenAITranslator(ITranslator):
    """
    Azure OpenAI-based translator.
    Implements Single Responsibility Principle - only handles translation.
    Follows Dependency Inversion Principle - depends on abstractions.
    """

    def __init__(self, config: TranslationConfiguration = TranslationConfiguration()):
        """
        Initialize the Azure OpenAI translator.
        
        Args:
            config: Translation configuration
        """
        self.config = config
        self.client = AzureOpenAI(
            api_key=settings.AZURE_OPENAI_API_KEY,
            api_version=settings.AZURE_OPENAI_API_VERSION,
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT
        )
        self.model = settings.AZURE_OPENAI_DEPLOYMENT_NAME
        
        logger.info("✅ AzureOpenAITranslator initialized")

    async def translate(
        self, 
        text: str, 
        target_language: Language, 
        context: Optional[str] = None
    ) -> TranslationResult:
        """
        Translate text to the target language using Azure OpenAI.
        
        Args:
            text: Text to translate
            target_language: Target language for translation
            context: Optional context (persona) for educational translation
            
        Returns:
            TranslationResult with translation details
        """
        try:
            logger.debug(f"🌐 Translating to {target_language.value}: '{text[:50]}...'")
            
            # Build translation prompt
            system_prompt, user_prompt = self._build_translation_prompts(
                text, target_language, context
            )
            
            # Perform translation with retry logic
            translated_text = await self._perform_translation_with_retry(
                system_prompt, user_prompt
            )
            
            # Clean up the translation result
            cleaned_translation = self._clean_translation_result(translated_text)
            
            # Detect source language (simple heuristic)
            source_language = self._detect_source_language(target_language)
            
            result = TranslationResult(
                original_text=text,
                translated_text=cleaned_translation,
                source_language=source_language,
                target_language=target_language,
                confidence=0.9,  # High confidence for Azure OpenAI
                source="azure_openai"
            )
            
            logger.debug(f"✅ Translation successful: '{text[:30]}...' -> '{cleaned_translation[:30]}...'")
            return result
            
        except Exception as e:
            logger.error(f"❌ Translation failed for '{text[:30]}...': {e}")
            
            # Return fallback result
            return self._create_fallback_result(text, target_language)

    def _build_translation_prompts(
        self, 
        text: str, 
        target_language: Language, 
        context: Optional[str] = None
    ) -> tuple[str, str]:
        """Build system and user prompts for translation."""
        
        # Get educational context for persona
        persona_context = self._get_persona_context(target_language, context)
        
        if target_language == Language.ROMANIAN:
            system_prompt = (
                "You are a precise translator specializing in educational content. "
                "Translate the following English educational query to Romanian. "
                f"Keep the educational meaning intact and consider the {persona_context}. "
                "Use natural Romanian expressions and educational terminology. "
                "Return ONLY the translated text, nothing else."
            )
            user_prompt = f'Translate this English educational query to Romanian: "{text}"'
            
        elif target_language == Language.ENGLISH:
            system_prompt = (
                "You are a precise translator specializing in educational content. "
                "Translate the following Romanian educational query to English. "
                f"Keep the educational meaning intact and consider the {persona_context}. "
                "Use natural English expressions and educational terminology. "
                "Return ONLY the translated text, nothing else."
            )
            user_prompt = f'Translate this Romanian educational query to English: "{text}"'
            
        else:
            raise ValueError(f"Unsupported target language: {target_language}")
        
        return system_prompt, user_prompt

    def _get_persona_context(self, target_language: Language, context: Optional[str]) -> str:
        """Get appropriate persona context for the target language."""
        if not context:
            context = "elev"  # default
        
        persona_context = {
            "elev": {
                Language.ROMANIAN: "context academic de elev",
                Language.ENGLISH: "academic student context"
            },
            "profesor": {
                Language.ROMANIAN: "context educațional de cadru didactic",
                Language.ENGLISH: "educational teaching context"
            },
            "parinte": {
                Language.ROMANIAN: "context educațional de sprijin parental",
                Language.ENGLISH: "parent educational support context"
            }
        }
        
        context_mapping = persona_context.get(context, persona_context["elev"])
        return context_mapping.get(target_language, context_mapping[Language.ENGLISH])

    async def _perform_translation_with_retry(
        self, 
        system_prompt: str, 
        user_prompt: str
    ) -> str:
        """Perform translation with retry logic."""
        max_retries = self.config.max_retries
        
        for attempt in range(max_retries):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=self.config.temperature,
                    max_tokens=self.config.max_tokens,
                    timeout=self.config.timeout
                )
                
                return response.choices[0].message.content.strip()
                
            except Exception as e:
                if attempt == max_retries - 1:  # Last attempt
                    raise e
                
                logger.warning(f"Translation attempt {attempt + 1} failed: {e}. Retrying...")
                await asyncio.sleep(1)  # Brief delay before retry
        
        raise Exception("Translation failed after all retries")

    def _clean_translation_result(self, translation: str) -> str:
        """Clean up the translation result from the API."""
        if not translation:
            return translation
        
        # Remove surrounding quotes if present
        if translation.startswith('"') and translation.endswith('"'):
            translation = translation[1:-1]
        elif translation.startswith("'") and translation.endswith("'"):
            translation = translation[1:-1]
        
        return translation.strip()

    def _detect_source_language(self, target_language: Language) -> Language:
        """Simple heuristic to detect source language based on target."""
        if target_language == Language.ROMANIAN:
            return Language.ENGLISH
        elif target_language == Language.ENGLISH:
            return Language.ROMANIAN
        else:
            return Language.UNKNOWN

    def _create_fallback_result(self, text: str, target_language: Language) -> TranslationResult:
        """Create a fallback result when translation fails."""
        return TranslationResult(
            original_text=text,
            translated_text=text,  # Return original text as fallback
            source_language=Language.UNKNOWN,
            target_language=target_language,
            confidence=0.0,  # Zero confidence for fallback
            source="fallback"
        )
