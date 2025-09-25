import asyncio
import logging
from app.infrastructure.moderation.azure_content_safety import AzureContentSafetyService, ContentSafetyResult

logger = logging.getLogger(__name__)

class InputModerationService:
    """
    Input moderation service using Azure AI Content Safety
    """
    
    def __init__(self, timeout_seconds: float = 10.0):
        self.content_safety = AzureContentSafetyService()
        self.timeout = timeout_seconds
        
        logger.info(f"Input Moderation Service V2 initialized with Azure Content Safety (timeout: {timeout_seconds}s)")
    
    async def validate_input_async(self, message: str) -> ContentSafetyResult:
        """
        Validate input using Azure AI Content Safety with timeout
        """
        if not message:
            return ContentSafetyResult(
                is_allowed=False,
                reason="Mesajul nu poate fi gol",
                confidence=1.0
            )
        
        if len(message) > 10000:  # Azure Content Safety limit
            return ContentSafetyResult(
                is_allowed=False,
                reason="Mesajul este prea lung. Te rog să-l scurtezi.",
                confidence=1.0
            )
        
        try:
            import concurrent.futures
            
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(self.content_safety.moderate_content, message)
                moderation_result = await asyncio.wait_for(
                    asyncio.wrap_future(future),
                    timeout=self.timeout
                )
            
            if not moderation_result.is_allowed:
                logger.info(f"Content blocked: {moderation_result.reason}")
            else:
                logger.debug("Content approved by Azure Content Safety")
                
            return moderation_result
            
        except asyncio.TimeoutError:
            logger.warning(f"Content Safety timeout after {self.timeout}s")
            # In case of timeout, allow content but warn (graceful degradation)
            return ContentSafetyResult(
                is_allowed=True,
                reason=f"Verificarea conținutului durează prea mult ({self.timeout}s). Continuăm cu prudență.",
                confidence=0.0
            )
        except Exception as e:
            logger.error(f"Content Safety service error: {str(e)}")
            # In case of error, allow content but warn (graceful degradation)
            return ContentSafetyResult(
                is_allowed=True,
                reason="Serviciul de verificare este temporar indisponibil. Continuăm cu prudență.",
                confidence=0.0
            )
