import logging
import asyncio
from typing import Dict, Optional
from dataclasses import dataclass
from azure.ai.contentsafety import ContentSafetyClient
from azure.core.credentials import AzureKeyCredential
from azure.core.exceptions import HttpResponseError
from azure.ai.contentsafety.models import AnalyzeTextOptions, TextCategory
from azure.core.pipeline.policies import RetryPolicy
from app.core.config import settings

logger = logging.getLogger(__name__)

@dataclass
class ContentSafetyResult:
    is_allowed: bool
    reason: str = ""
    confidence: float = 0.0
    categories: Optional[Dict[str, bool]] = None
    category_scores: Optional[Dict[str, float]] = None
    severity_levels: Optional[Dict[str, int]] = None

class AzureContentSafetyService:
    """
    Azure AI Content Safety Service
    """
    
    def __init__(self):
        self.endpoint = settings.CONTENT_SAFETY_ENDPOINT
        self.api_key = settings.CONTENT_SAFETY_KEY
        
        # Initialize the official Azure AI Content Safety client
        if self.api_key and self.endpoint:
            # Configure retry policy for MAXIMUM speed
            retry_policy = RetryPolicy(
                retry_total=1,
                retry_backoff_factor=0.1,
                retry_on_status_codes=[429, 500, 502, 503, 504]
            )
            
            self.client = ContentSafetyClient(
                endpoint=self.endpoint, 
                credential=AzureKeyCredential(self.api_key),
                retry_policy=retry_policy
            )
        else:
            self.client = None
            logger.warning("Azure Content Safety not configured - missing CONTENT_SAFETY_ENDPOINT or CONTENT_SAFETY_KEY")
        
        # Thresholds for each category (0-7 scale, where higher = more severe)
        # For educational content, we use stricter thresholds
        self.severity_thresholds = {
            "Hate": 1,        # Block severity 2+ for hate speech
            "SelfHarm": 4,    # Block severity 4+ for self-harm (allow educational discussion)
            "Sexual": 1,      # Block severity 2+ for sexual content (strict for education)
            "Violence": 1     # Block severity 4+ for violence (allow historical/educational)
        }
        
        # Friendly, English user-facing explanation messages for each category
        self.category_messages = {
            'Hate': 'The message contains hate or discriminatory language.',
            'SelfHarm': 'The message contains concerning self-harm references.',
            'Sexual': 'The message includes inappropriate sexual content.',
            'Violence': 'The message contains violent descriptions not suitable for an educational setting.'
        }
        
        logger.info("Azure AI Content Safety Service initialized")
    
    def moderate_content(self, text: str) -> ContentSafetyResult:
        """
        Moderate content using Azure AI Content Safety (synchronous)
        """
        return asyncio.run(self.moderate_content_async(text))
        
    async def moderate_content_async(self, text: str) -> ContentSafetyResult:
        """
        Moderate content using Azure AI Content Safety (asynchronous)
        """
        if not text or not text.strip():
            return ContentSafetyResult(
                is_allowed=False,
                reason="Message cannot be empty.",
                confidence=1.0
            )
        
        # Check text length limit (10K characters for Content Safety)
        if len(text) > 10000:
            return ContentSafetyResult(
                is_allowed=False,
                reason="Message is too long. Please shorten it.",
                confidence=1.0
            )
        
        if not self.client:
            return ContentSafetyResult(
                is_allowed=False,
                reason="Azure Content Safety is not configured.",
                confidence=0.0
            )
        
        try:
            # Create request using official SDK with minimal options for speed
            request = AnalyzeTextOptions(text=text.strip())
            
            # Use asyncio.to_thread for better async performance
            logger.debug(f"Calling Azure Content Safety API for text: '{text[:50]}...'")
            response = await asyncio.to_thread(self.client.analyze_text, request)
            logger.debug("Azure Content Safety API call completed")
            
            return self._process_sdk_response(response, text)
            
        except HttpResponseError as e:
            logger.error(f"Azure Content Safety HTTP error: {e}")
            if e.error:
                logger.error(f"Error code: {e.error.code}")
                logger.error(f"Error message: {e.error.message}")
            
            # For API errors, allow content but log the issue (graceful degradation)
            return ContentSafetyResult(
                is_allowed=True,
                reason="Moderation service is temporarily unavailable.",
                confidence=0.0
            )
            
        except Exception as e:
            logger.error(f"Azure Content Safety service failed: {str(e)}")
            
            # In case of network errors, allow content but log the issue
            return ContentSafetyResult(
                is_allowed=True,
                reason=f"Moderation service is temporarily unavailable: {str(e)[:100]}",
                confidence=0.0
            )
    
    def _process_sdk_response(self, response, original_text: str) -> ContentSafetyResult:
        try:
            categories = {}
            category_scores = {}
            severity_levels = {}
            blocked_categories = []
            
            # Extract results using SDK response structure
            hate_result = next((item for item in response.categories_analysis if item.category == TextCategory.HATE), None)
            self_harm_result = next((item for item in response.categories_analysis if item.category == TextCategory.SELF_HARM), None)
            sexual_result = next((item for item in response.categories_analysis if item.category == TextCategory.SEXUAL), None)
            violence_result = next((item for item in response.categories_analysis if item.category == TextCategory.VIOLENCE), None)
            
            # Process each category result
            for category_name, result in [("Hate", hate_result), ("SelfHarm", self_harm_result), ("Sexual", sexual_result), ("Violence", violence_result)]:
                if result:
                    severity = result.severity
                    
                    # Store results
                    categories[category_name] = severity > 0
                    severity_levels[category_name] = severity
                    
                    # Convert severity (0-7) to confidence score (0.0-1.0)
                    confidence_score = min(severity / 7.0, 1.0)
                    category_scores[category_name] = confidence_score
                    
                    # Check if this category should block the content
                    threshold = self.severity_thresholds.get(category_name, 4)
                    if severity >= threshold:
                        blocked_categories.append((category_name, severity, confidence_score))
                else:
                    # No result for this category
                    categories[category_name] = False
                    severity_levels[category_name] = 0
                    category_scores[category_name] = 0.0
            
            # Determine if content should be blocked
            if blocked_categories:
                # Find the most severe violation
                primary_violation = max(blocked_categories, key=lambda x: x[1])
                category_name, severity_level, confidence = primary_violation
                
                friendly_message = self.category_messages.get(
                    category_name,
                    'The content violates usage policies.'
                )
                
                logger.warning(
                    f"Content blocked by Azure Content Safety: category={category_name}, "
                    f"severity={severity_level}, text='{original_text[:50]}...'"
                )
                
                return ContentSafetyResult(
                    is_allowed=False,
                    reason=friendly_message,
                    confidence=confidence,
                    categories=categories,
                    category_scores=category_scores,
                    severity_levels=severity_levels
                )
            
            # Content is allowed
            logger.debug("Content approved by Azure Content Safety")
            
            # Calculate overall confidence (1 - max severity score)
            max_score = max(category_scores.values()) if category_scores else 0.0
            overall_confidence = 1.0 - max_score
            
            return ContentSafetyResult(
                is_allowed=True,
                reason="Content approved.",
                confidence=overall_confidence,
                categories=categories,
                category_scores=category_scores,
                severity_levels=severity_levels
            )
            
        except Exception as e:
            logger.error(f"Error processing Content Safety SDK response: {str(e)}")
            return ContentSafetyResult(
                is_allowed=True,
                reason=f"Error processing moderation result: {str(e)[:100]}",
                confidence=0.0
            )
