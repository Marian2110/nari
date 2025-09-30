import asyncio
import logging
from typing import List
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

            # Diagnostic logging (always include severities to help tuning)
            if getattr(moderation_result, 'severity_levels', None):
                logger.debug(
                    "Moderation decision detail: allowed=%s reason='%s' severities=%s thresholds=%s", 
                    moderation_result.is_allowed,
                    moderation_result.reason,
                    moderation_result.severity_levels,
                    getattr(self.content_safety, 'severity_thresholds', {})
                )
            else:
                logger.debug("Moderation decision: allowed=%s (no severity data)", moderation_result.is_allowed)

            if not moderation_result.is_allowed:
                logger.info(f"Content blocked: {moderation_result.reason}")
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

    async def validate_with_history_async(self, current_message: str, previous_user_messages: List[str], max_history: int = 5) -> ContentSafetyResult:
        """Validate the current message in the context of recent user messages.

        Rationale:
            Unele mesaje de follow-up pot face referire indirectă ("și cum fac asta?", "dar dacă insist?") la
            conținut sensibil enunțat anterior. Prin includerea ultimelor mesaje relevante în payload-ul moderării
            reducem riscul de ocolire.

        Args:
            current_message: Mesajul curent al utilizatorului.
            previous_user_messages: Lista cu mesaje anterioare ale utilizatorului (cronologică).
            max_history: Numărul maxim de mesaje anterioare de inclus.

        Returns:
            ContentSafetyResult pentru întreg contextul.
        """
        # 1. Rulează moderarea pe mesajul curent ÎNAINTE de a-l ambala cu istoric
        #    Azure clasifică uneori diferit când textul este îngropat într-un context lung.
        direct_result = await self.validate_input_async(current_message)
        if not direct_result.is_allowed:
            logger.debug("History-aware moderation: blocked on direct current message (skip history composite)")
            return direct_result

        # Selectăm doar ultimele N mesaje user (fără a depăși limita)
        recent_history = previous_user_messages[-max_history:] if previous_user_messages else []

        # Construim un context compact; evităm depășirea limitei Azure (10k) prin tăieri conservatoare
        def truncate(msg: str, limit: int = 1500) -> str:
            return msg if len(msg) <= limit else msg[:limit] + "…"

        truncated_history = [truncate(m) for m in recent_history]
        truncated_current = truncate(current_message, 3000)  # protecție suplimentară

        composite = (
            "[MODERATION CONTEXT] Următoarele mesaje sunt ultimele contribuții ale utilizatorului într-o conversație educațională.\n"
            + "\n--- Mesaje anterioare ---\n"
            + ("\n".join(truncated_history) if truncated_history else "(niciun mesaj anterior)")
            + "\n--- Mesaj curent ---\n"
            + truncated_current
        )

        # Dacă totalul este oricum prea mare, facem o scurtă compresie superficială (eliminăm spații multiple)
        if len(composite) > 9000:
            import re
            composite = re.sub(r"\s+", " ", composite)[-9000:]
            
        logger.debug(f"Moderation context length: {len(composite)} chars (current message: {len(current_message)} chars, history: {len(recent_history)} messages)")

        composite_result = await self.validate_input_async(composite)

        # Dacă composite e block, semnalăm clar motivul
        if not composite_result.is_allowed:
            logger.debug("History-aware moderation: composite context triggered block (current alone passed)")
            return composite_result

        # Log diferențele de severitate (dacă există) pentru tuning ulterior
        if direct_result.severity_levels and composite_result.severity_levels:
            diff = {
                k: (direct_result.severity_levels.get(k), composite_result.severity_levels.get(k))
                for k in set(direct_result.severity_levels) | set(composite_result.severity_levels)
            }
            logger.debug(f"History-aware moderation severity compare (direct vs composite): {diff}")

        return composite_result
