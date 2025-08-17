"""
Translation Service pentru îmbunătățirea căutărilor cross-linguale în RAG system.

Acest service rezolvă problema bi-direcțională:
- Query în română + documente în engleză  
- Query în engleză + documente în română
"""
import logging
from typing import Dict, List, Optional, Tuple
import asyncio
from openai import AzureOpenAI

from app.core.config import settings

logger = logging.getLogger(__name__)


class TranslationService:
    """Service pentru traducerea query-urilor în scopul căutărilor cross-linguale bi-direcționale."""
    
    def __init__(self):
        """Initialize translation service cu Azure OpenAI."""
        self.client = AzureOpenAI(
            api_key=settings.AZURE_OPENAI_API_KEY,
            api_version=settings.AZURE_OPENAI_API_VERSION,
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT
        )
        self.model = settings.AZURE_OPENAI_DEPLOYMENT_NAME
        
        # Cache pentru traduceri recente pentru a evita requests duplicate
        self._translation_cache = {}
        self._max_cache_size = 200
        
        logger.info("✅ Translation Service initialized for bi-directional cross-lingual search")
    
    def _get_cache_key(self, text: str, target_lang: str) -> str:
        """Generate cache key pentru traducere."""
        return f"{target_lang}:{hash(text)}"
    
    def _add_to_cache(self, text: str, target_lang: str, translation: str):
        """Adaugă traducere în cache cu LRU management."""
        cache_key = self._get_cache_key(text, target_lang)
        
        # Simple LRU - dacă cache-ul este plin, elimină primul element
        if len(self._translation_cache) >= self._max_cache_size:
            # Remove oldest entry
            oldest_key = next(iter(self._translation_cache))
            del self._translation_cache[oldest_key]
        
        self._translation_cache[cache_key] = translation
    
    def _get_from_cache(self, text: str, target_lang: str) -> Optional[str]:
        """Obține traducere din cache dacă există."""
        cache_key = self._get_cache_key(text, target_lang)
        return self._translation_cache.get(cache_key)
    
    def detect_language(self, text: str) -> str:
        """
        Detectează limba unui text (îmbunătățit pentru română vs engleză).
        
        Args:
            text: Textul de analizat
            
        Returns:
            Codul de limbă detectat ("ro", "en", "mixed", "unknown")
        """
        # Extended indicators pentru detectare mai precisă
        romanian_indicators = [
            'cu', 'de', 'la', 'în', 'pe', 'să', 'că', 'și', 'pentru', 'este', 'sunt', 
            'dacă', 'când', 'unde', 'cum', 'care', 'ce', 'cine', 'despre', 'către',
            'prin', 'după', 'înainte', 'între', 'asupra', 'din', 'unei', 'unei',
            'această', 'acestea', 'aceasta', 'aceste', 'unui', 'unor', 'toate'
        ]
        
        english_indicators = [
            'the', 'and', 'or', 'is', 'are', 'in', 'on', 'at', 'to', 'for', 'with',
            'that', 'this', 'these', 'those', 'what', 'when', 'where', 'how', 'who',
            'which', 'about', 'from', 'by', 'after', 'before', 'between', 'over',
            'under', 'through', 'during', 'would', 'could', 'should', 'will', 'can'
        ]
        
        text_lower = text.lower()
        words = text_lower.split()
        
        if not words:
            return "unknown"
        
        romanian_score = sum(1 for word in words if word in romanian_indicators)
        english_score = sum(1 for word in words if word in english_indicators)
        
        total_words = len(words)
        ro_ratio = romanian_score / total_words
        en_ratio = english_score / total_words
        
        # Threshold-uri pentru clasificare
        if ro_ratio > 0.15 and ro_ratio > en_ratio * 1.5:
            return "ro"
        elif en_ratio > 0.15 and en_ratio > ro_ratio * 1.5:
            return "en"
        elif ro_ratio > 0.05 and en_ratio > 0.05:
            return "mixed"
        else:
            return "unknown"
    
    async def translate_query(self, query: str, target_language: str = "en", 
                            persona: str = "elev") -> Dict[str, str]:
        """
        Traduce query-ul în limba specificată pentru căutări mai eficiente.
        
        Args:
            query: Query-ul original
            target_language: Limba țintă pentru traducere ("en" sau "ro")  
            persona: Persona utilizatorului pentru context educațional
            
        Returns:
            Dictionary cu traducerea și metadate
        """
        # Verifică cache-ul mai întâi
        cached_translation = self._get_from_cache(query, target_language)
        if cached_translation:
            logger.info(f"🔄 Translation cache hit for: '{query[:30]}...'")
            return {
                "original_query": query,
                "translated_query": cached_translation,
                "target_language": target_language,
                "source": "cache"
            }
        
        try:
            logger.info(f"🌐 Translating query to {target_language}: '{query[:50]}...'")
            
            # Context educațional pentru persona - adaptat pentru ambele limbi
            persona_context = {
                "elev": {
                    "ro": "context academic de elev", 
                    "en": "academic student context"
                },
                "profesor": {
                    "ro": "context educațional de cadru didactic",
                    "en": "educational teaching context"
                }, 
                "parinte": {
                    "ro": "context educațional de sprijin parental",
                    "en": "parent educational support context"
                }
            }
            
            context = persona_context.get(persona, {"ro": "context educațional", "en": "educational context"})
            context_text = context.get(target_language, context["en"])
            
            # Adaptăm prompt-ul în funcție de limba țintă
            if target_language == "ro":
                system_prompt = (
                    "You are a precise translator specializing in educational content. "
                    "Translate the following English educational query to Romanian. "
                    f"Keep the educational meaning intact and consider the {context_text}. "
                    "Use natural Romanian expressions and educational terminology. "
                    "Return ONLY the translated text, nothing else."
                )
                user_prompt = f"Translate this English educational query to Romanian: \"{query}\""
            else:  # target_language == "en"
                system_prompt = (
                    "You are a precise translator specializing in educational content. "
                    "Translate the following Romanian educational query to English. "
                    f"Keep the educational meaning intact and consider the {context_text}. "
                    "Use natural English expressions and educational terminology. "
                    "Return ONLY the translated text, nothing else."
                )
                user_prompt = f"Translate this Romanian educational query to English: \"{query}\""
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.1,  # Low temperature pentru traduceri consistente
                max_tokens=200
            )
            
            translated_query = response.choices[0].message.content.strip()
            
            # Remove quotes dacă există
            if translated_query.startswith('"') and translated_query.endswith('"'):
                translated_query = translated_query[1:-1]
            
            # Add to cache
            self._add_to_cache(query, target_language, translated_query)
            
            logger.info(f"✅ Translation successful: '{query}' -> '{translated_query}'")
            
            return {
                "original_query": query,
                "translated_query": translated_query,
                "target_language": target_language,
                "source": "azure_openai"
            }
            
        except Exception as e:
            logger.error(f"❌ Translation failed for query '{query}': {e}")
            # Fallback la query original
            return {
                "original_query": query,
                "translated_query": query,
                "target_language": target_language,
                "source": "fallback_original"
            }
    
    async def create_cross_lingual_queries(self, query: str, persona: str = "elev") -> List[Dict[str, any]]:
        """
        Creează multiple variante ale query-ului pentru căutări cross-linguale bi-direcționale.
        
        Args:
            query: Query original 
            persona: Persona utilizatorului
            
        Returns:
            Lista de query-uri cu weights pentru căutare optimizată
        """
        queries = []
        detected_lang = self.detect_language(query)
        
        logger.info(f"🔍 Creating cross-lingual queries for '{query[:30]}...' (detected: {detected_lang})")
        
        # 1. Query original - întotdeauna primul
        queries.append({
            "query": query,
            "language": detected_lang,
            "type": "original",
            "weight": 1.0,
            "priority": 1
        })
        
        # 2. Traducere în cealaltă limbă principală
        if detected_lang == "ro":
            # Query româna -> traduce în engleză
            translation_result = await self.translate_query(query, "en", persona)
            if translation_result["translated_query"] != query:
                queries.append({
                    "query": translation_result["translated_query"],
                    "language": "en",
                    "type": "translated",
                    "weight": 0.95,  # Slightly lower weight
                    "priority": 2
                })
        elif detected_lang == "en":
            # Query engleză -> traduce în română
            translation_result = await self.translate_query(query, "ro", persona)
            if translation_result["translated_query"] != query:
                queries.append({
                    "query": translation_result["translated_query"],
                    "language": "ro", 
                    "type": "translated",
                    "weight": 0.95,
                    "priority": 2
                })
        elif detected_lang == "mixed" or detected_lang == "unknown":
            # Pentru queries mixte sau necunoscute, încearcă ambele traduceri
            en_translation = await self.translate_query(query, "en", persona)
            if en_translation["translated_query"] != query:
                queries.append({
                    "query": en_translation["translated_query"],
                    "language": "en",
                    "type": "translated_en",
                    "weight": 0.85,
                    "priority": 2
                })
            
            ro_translation = await self.translate_query(query, "ro", persona)
            if ro_translation["translated_query"] != query:
                queries.append({
                    "query": ro_translation["translated_query"],
                    "language": "ro",
                    "type": "translated_ro", 
                    "weight": 0.85,
                    "priority": 3
                })
        
        # 3. Variante simplificate pentru queries complexe (>6 cuvinte)
        if len(query.split()) > 6:
            simplified_query = await self._simplify_query(query, persona, detected_lang)
            if simplified_query != query and len(simplified_query) > 3:
                queries.append({
                    "query": simplified_query,
                    "language": detected_lang,
                    "type": "simplified",
                    "weight": 0.7,
                    "priority": 4
                })
        
        # Sort by priority
        queries.sort(key=lambda x: x["priority"])
        
        logger.info(f"🔍 Generated {len(queries)} cross-lingual query variants")
        return queries
    
    async def _simplify_query(self, query: str, persona: str, detected_lang: str) -> str:
        """
        Simplifică query-uri complexe pentru căutări mai eficiente.
        
        Args:
            query: Query complex
            persona: Persona pentru context
            detected_lang: Limba detectată
            
        Returns:
            Query simplificat
        """
        try:
            # Adaptăm prompt-ul în funcție de limba detectată
            if detected_lang == "ro":
                system_prompt = (
                    "You are an expert at simplifying educational queries. "
                    "Extract the core question or main topic from this Romanian query. "
                    "Keep it educational and relevant. Respond in Romanian. "
                    "Return ONLY the simplified query, nothing else."
                )
                user_prompt = f"Simplifică această întrebare educațională românească la esența ei: \"{query}\""
            else:
                system_prompt = (
                    "You are an expert at simplifying educational queries. "
                    "Extract the core question or main topic from this English query. "
                    "Keep it educational and relevant. Respond in English. "
                    "Return ONLY the simplified query, nothing else."
                )
                user_prompt = f"Simplify this English educational query to its core meaning: \"{query}\""
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.1,
                max_tokens=100
            )
            
            simplified = response.choices[0].message.content.strip()
            
            # Remove quotes dacă există  
            if simplified.startswith('"') and simplified.endswith('"'):
                simplified = simplified[1:-1]
                
            return simplified if simplified else query
            
        except Exception as e:
            logger.warning(f"Query simplification failed: {e}")
            return query
    
    def calculate_cross_lingual_score(self, original_score: float, query_info: Dict, 
                                    match_language: str = None) -> float:
        """
        Ajustează scorul pentru căutări cross-linguale.
        
        Args:
            original_score: Scorul original de similaritate
            query_info: Informații despre query (din create_cross_lingual_queries)
            match_language: Limba documentului găsit (opcional)
            
        Returns:
            Scorul ajustat pentru cross-lingual match
        """
        adjusted_score = original_score * query_info["weight"]
        
        # Bonus pentru matches în aceeași limbă ca query-ul original
        if match_language and match_language == query_info.get("language"):
            adjusted_score *= 1.1  # 10% bonus pentru same-language match
        
        # Penalty pentru queries simplificate
        if query_info["type"] == "simplified":
            adjusted_score *= 0.9  # 10% penalty pentru simplificare
        
        return min(adjusted_score, 1.0)  # Cap la 1.0
