"""
Query Rewriter: turns vague follow-ups into standalone, specific queries optimized for retrieval.
"""
import logging
from typing import List, Dict

from openai.lib.azure import AzureOpenAI

from app.core.config import settings

logger = logging.getLogger(__name__)


class QueryRewriter:
    def __init__(self):
        self.client = AzureOpenAI(
            api_key=settings.AZURE_OPENAI_API_KEY,
            api_version=settings.AZURE_OPENAI_API_VERSION,
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT
        )
        self.model = settings.AZURE_OPENAI_DEPLOYMENT_NAME
        self.temperature = settings.QUERY_REWRITE_TEMPERATURE

    def _build_prompt(self, user_text: str, recent_chat: List[Dict], last_citations: List[str], persona: str) -> List[Dict]:
        convo_lines = []
        for turn in recent_chat[-settings.QUERY_REWRITE_MAX_HISTORY_TURNS * 2:]:
            # Handle different formats of chat history
            if isinstance(turn, dict):
                role = turn.get("role", "user")
                text = turn.get("content", turn.get("text", ""))[:400]
            else:
                # Fallback for string format
                role = "user"
                text = str(turn)[:400]
            
            prefix = "USER" if role == "user" else "ASSISTANT"
            convo_lines.append(f"{prefix}: {text}")
        
        convo = "\n".join(convo_lines[-6:])
        
        # Handle document citations safely
        if last_citations and len(last_citations) > 0:
            # Extract just filenames if they're dict objects
            doc_names = []
            for citation in last_citations[:4]:
                if isinstance(citation, dict):
                    doc_names.append(citation.get('filename', str(citation)))
                else:
                    doc_names.append(str(citation))
            docs = ", ".join(doc_names)
        else:
            docs = "(niciun document specific)"
        
        # Define persona-specific context
        persona_contexts = {
            'elev': {
                'role_desc': 'un elev care vrea să înțeleagă și să-și îmbunătățească experiența școlară',
                'perspective': 'din perspectiva unui elev',
                'examples': [
                    "'mai multe detalii' → 'Care sunt mai multe detalii despre cum pot să-mi îmbunătățesc rezultatele la învățare?'",
                    "'ce înseamnă asta' → 'Ce înseamnă motivația în învățare și cum mă poate ajuta să am rezultate mai bune?'",
                    "'spune-mi mai mult' → 'Spune-mi mai mult despre strategiile de învățare eficientă pe care le pot folosi'"
                ]
            },
            'profesor': {
                'role_desc': 'un profesor care caută strategii și metode pentru îmbunătățirea procesului educațional',
                'perspective': 'din perspectiva unui cadru didactic',
                'examples': [
                    "'mai multe detalii' → 'Care sunt mai multe detalii despre metodele de gestionare eficientă a clasei?'",
                    "'ce înseamnă asta' → 'Ce înseamnă diferențierea în predare și cum o pot implementa în lecțiile mele?'",
                    "'spune-mi mai mult' → 'Spune-mi mai mult despre strategiile de motivare a elevilor în procesul de învățare'"
                ]
            },
            'parinte': {
                'role_desc': 'un părinte care dorește să-și sprijine copilul în parcursul educațional',
                'perspective': 'din perspectiva unui părinte',
                'examples': [
                    "'mai multe detalii' → 'Care sunt mai multe detalii despre cum pot să-mi ajut copilul să se adapteze la școală?'",
                    "'ce înseamnă asta' → 'Ce înseamnă implicarea părinților în educație și cum pot contribui mai eficient?'",
                    "'spune-mi mai mult' → 'Spune-mi mai mult despre modalitățile prin care pot susține învățarea copilului acasă'"
                ]
            }
        }
        
        current_persona = persona_contexts.get(persona, persona_contexts['elev'])
        examples_text = "\n".join([f"  {ex}" for ex in current_persona['examples']])
        
        sys = (
            "Ești un expert în transformarea întrebărilor vage în întrebări specifice și clare pentru căutare în documente educaționale. "
            "Analizează conversația și transformă întrebarea utilizatorului într-o întrebare completă, detaliată și specifică. "
            "IMPORTANT: Întrebarea rescrisă trebuie să sune ca și cum ar fi fost pusă direct de utilizator, NU ca o întrebare pe care tu o pui utilizatorului. "
            f"Utilizatorul este {current_persona['role_desc']}, deci întrebarea trebuie formulată {current_persona['perspective']}. "
            "Folosește contextul conversației pentru a înțelege despre ce subiect vorbește utilizatorul și completează întrebarea cu informații specifice pentru rolul său."
        )
        
        user = (
            f"ROLUL UTILIZATORULUI: {persona.upper()} - {current_persona['role_desc']}\n\n"
            f"CONTEXT CONVERSAȚIE:\n{convo}\n\n"
            f"SURSE DISPONIBILE: {docs}\n\n"
            f"ÎNTREBAREA UTILIZATORULUI: \"{user_text}\"\n\n"
            f"Rescrie această întrebare vagă într-o întrebare completă și specifică care să includă contextul din conversație și să fie relevantă pentru rolul de {persona}. "
            "Întrebarea rescrisă trebuie să sune natural, ca și cum utilizatorul ar fi pus-o direct, și să fie optimizată pentru găsirea informațiilor relevante în documente.\n\n"
            f"Exemple de transformări corecte pentru rolul de {persona}:\n{examples_text}\n\n"
            "Returnează DOAR întrebarea rescrisă, fără explicații suplimentare:"
        )
        
        return [
            {"role": "system", "content": sys},
            {"role": "user", "content": user}
        ]

    def rewrite(self, user_text: str, recent_chat: List[Dict], last_citations: List[str], persona: str) -> str:
        if not persona:
            raise ValueError("Persona parameter is mandatory for query rewriting")
            
        try:
            messages = self._build_prompt(user_text, recent_chat or [], last_citations or [], persona)
            
            # LOG THE COMPLETE PROMPT BEING SENT TO AI
            logger.info(f"🔄 QUERY REWRITER PROMPT for persona '{persona}' and query '{user_text}':")
            logger.info("=" * 80)
            for i, msg in enumerate(messages):
                logger.info(f"--- MESSAGE {i+1} ({msg['role'].upper()}) ---")
                logger.info(msg['content'])
                logger.info("-" * 60)
            logger.info("=" * 80)
            
            resp = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=96
            )
            text = (resp.choices[0].message.content or "").strip()
            # Guardrails: single line, non-empty
            if not text or "\n" in text:
                return user_text
            return text
        except Exception as e:
            logger.warning(f"Query rewrite failed, falling back to original: {e}")
            return user_text


def is_followup(text: str) -> bool:
    if not text:
        return False
    t = text.strip().lower()
    short = len(t) < 20
    patterns = ["spune-mi mai multe", "spune-mi mai mult", "tell me more", "mai multe", "ce înseamnă asta", "detaliază"]
    anaphora = any(p in t for p in ["asta", "acelea", "ele", "acela", "it", "they", "this", "that"])
    return short or anaphora or any(p in t for p in patterns)
