"""
OpenAI Direct Moderation Service
"""
import logging
from typing import Dict
from dataclasses import dataclass
from openai import AsyncOpenAI
from app.core.config import settings

logger = logging.getLogger(__name__)

@dataclass
class ModerationResult:
    is_allowed: bool
    reason: str = ""
    confidence: float = 0.0
    categories: Dict[str, bool] = None
    category_scores: Dict[str, float] = None

class OpenAIModerationService:
    """
    OpenAI Direct Moderation
    """
    
    def __init__(self):
        # Use OpenAI directly (not Azure)
        self.client = AsyncOpenAI(
            api_key=settings.OPENAI_API_KEY
        )
        
        # Romanian error messages for users
        self.category_messages = {
            'harassment': 'Mesajul conține limbaj de hărțuire. Te rog să fii respectuos în conversație.',
            'harassment/threatening': 'Mesajul conține amenințări. Nu pot continua cu acest tip de conținut.',
            'hate': 'Mesajul promovează ură sau discriminare. Te rog să reformulezi într-un mod constructiv.',
            'hate/threatening': 'Mesajul conține amenințări bazate pe ură. Nu pot procesa acest conținut.',
            'self-harm': 'Mesajul conține referințe la auto-vătămare. Dacă ai nevoie de ajutor, contactează o linie de suport.',
            'self-harm/intent': 'Dacă ai gânduri de auto-vătămare, te rog să contactezi imediat o linie de suport: 0800 801 200.',
            'self-harm/instructions': 'Nu pot furniza sau procesa instrucțiuni periculoase.',
            'sexual': 'Mesajul conține conținut sexual neadecvat. Sunt un asistent educațional.',
            'sexual/minors': 'Nu pot procesa conținut sexual cu referințe la minori.',
            'violence': 'Mesajul conține referințe la violență. Te rog să reformulezi.',
            'violence/graphic': 'Mesajul conține descrieri grafice de violență. Nu pot continua cu acest conținut.',
            'illicit': 'Mesajul conține referințe la activități ilegale.',
            'illicit/violent': 'Mesajul conține instrucțiuni pentru activități ilegale violente.'
        }
        
        logger.info("OpenAI Direct Moderation Service initialized")
    
    async def moderate_content(self, text: str) -> ModerationResult:
        """
        Moderate content using OpenAI's free moderation API
        """
        if not text or not text.strip():
            return ModerationResult(
                is_allowed=False,
                reason="Mesajul nu poate fi gol",
                confidence=1.0
            )
        
        try:
            # Use OpenAI's free moderation endpoint
            response = await self.client.moderations.create(
                model="omni-moderation-latest",  # Latest model with most categories
                input=text.strip()
            )
            
            result = response.results[0]
            
            if result.flagged:
                logger.warning(f"Content flagged by OpenAI moderation: {text[:50]}...")
                
                # Find category with highest score
                categories = result.categories.__dict__
                scores = result.category_scores.__dict__
                
                flagged_categories = [cat for cat, flagged in categories.items() if flagged]
                
                if flagged_categories:
                    # Category with highest risk
                    primary_category = max(flagged_categories, key=lambda cat: scores[cat])
                    primary_score = scores[primary_category]
                    
                    friendly_message = self.category_messages.get(
                        primary_category,
                        'Conținutul nu respectă politicile de utilizare. Te rog să reformulezi.'
                    )
                    
                    return ModerationResult(
                        is_allowed=False,
                        reason=friendly_message,
                        confidence=primary_score,
                        categories=categories,
                        category_scores=scores
                    )
            
            # Content is clean
            logger.debug("Content approved by OpenAI moderation")
            max_score = max(result.category_scores.__dict__.values())
            
            return ModerationResult(
                is_allowed=True,
                reason="Conținutul a fost aprobat",
                confidence=1.0 - max_score,
                categories=result.categories.__dict__,
                category_scores=result.category_scores.__dict__
            )
            
        except Exception as e:
            logger.error(f"OpenAI moderation service failed: {str(e)}")
            
            if "api_key" in str(e).lower():
                return ModerationResult(
                    is_allowed=False,
                    reason="API key OpenAI lipsește sau incorect. Te rog să configurezi OPENAI_API_KEY.",
                    confidence=0.0
                )
            else:
                # In case of other errors, allow content but log the issue
                return ModerationResult(
                    is_allowed=True,
                    reason=f"Serviciul de moderare este temporar indisponibil: {str(e)}",
                    confidence=0.0
                )