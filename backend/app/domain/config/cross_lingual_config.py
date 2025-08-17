"""
Configuration classes for cross-lingual system.
Centralizes all magic numbers and constants.
"""
from dataclasses import dataclass
from typing import Dict, List
# BaseSettings removed - not needed for dataclasses


@dataclass(frozen=True)
class SimilarityThresholds:
    """Configuration for similarity thresholds"""
    base_threshold: float = 0.55
    cross_lingual_threshold: float = 0.45
    high_confidence: float = 0.75
    medium_confidence: float = 0.55
    margin_threshold: float = 0.02


@dataclass(frozen=True)
class CrossLingualWeights:
    """Configuration for cross-lingual query weights"""
    original_query: float = 1.0
    translated_query: float = 0.95
    mixed_language_translation: float = 0.85
    simplified_query: float = 0.7
    same_language_bonus: float = 1.1
    simplification_penalty: float = 0.9


@dataclass(frozen=True)
class CacheConfiguration:
    """Configuration for translation cache"""
    max_size: int = 200
    default_ttl: int = 3600  # seconds


@dataclass(frozen=True)
class TranslationConfiguration:
    """Configuration for translation service"""
    temperature: float = 0.1
    max_tokens: int = 200
    timeout: int = 30  # seconds
    max_retries: int = 3


@dataclass(frozen=True)
class QueryProcessingConfiguration:
    """Configuration for query processing"""
    max_context_tokens: int = 3000
    top_k_results: int = 8
    rerank_threshold: int = 60
    max_query_expansions: int = 2
    complex_query_word_threshold: int = 6


class LanguageIndicators:
    """Language detection indicators"""
    
    ROMANIAN_INDICATORS = frozenset([
        # With diacritics
        'cu', 'de', 'la', 'în', 'pe', 'să', 'că', 'și', 'pentru', 'este', 'sunt',
        'dacă', 'când', 'unde', 'cum', 'care', 'ce', 'cine', 'despre', 'către',
        'prin', 'după', 'înainte', 'între', 'asupra', 'din', 'unei', 'unor',
        'această', 'acestea', 'aceasta', 'aceste', 'unui', 'toate',
        'aș', 'vrea', 'doresc', 'vreau', 'studiez', 'învăț', 'merg', 'fac',
        # Without diacritics (common user input)
        'in', 'sa', 'ca', 'si', 'daca', 'cand', 'inainte', 'intre', 'as'
    ])
    
    ENGLISH_INDICATORS = frozenset([
        'the', 'and', 'or', 'is', 'are', 'in', 'on', 'at', 'to', 'for', 'with',
        'that', 'this', 'these', 'those', 'what', 'when', 'where', 'how', 'who',
        'which', 'about', 'from', 'by', 'after', 'before', 'between', 'over',
        'under', 'through', 'during', 'would', 'could', 'should', 'will', 'can'
    ])
    
    DETECTION_THRESHOLDS = {
        'strong_language_ratio': 0.15,
        'dominance_factor': 1.5,
        'mixed_language_min_ratio': 0.05
    }


class EducationalContext:
    """Educational context and patterns"""
    
    EDUCATIONAL_PATTERNS = {
        'ce este': 'definiție concept explicare',
        'ce sunt': 'definiție concepte explicare',
        'cum să': 'proces metodă procedură ghid',
        'cum pot': 'proces metodă procedură ghid',
        'cum functioneaza': 'functionare mecanism proces',
        'de ce': 'cauză motiv explicație',
        'pentru ce': 'scop obiectiv motivație',
        'când': 'timp perioadă moment',
        'unde': 'locație situație context loc',
        'cine': 'persoană responsabil',
        'care sunt': 'listă enumerare exemple',
        'exemple': 'exemplificare ilustrare cazuri',
        'diferența': 'comparație contrast deosebire',
        'avantaje': 'beneficii pozitive plus',
        'dezavantaje': 'negative minus probleme'
    }
    
    PERSONA_CONTEXT = {
        'elev': 'explicație simplă exemple practice exerciții',
        'profesor': 'metodologie pedagogică resurse didactice strategii predare',
        'parinte': 'ghidare sprijin acasă progres dezvoltare copil'
    }
    
    EDUCATIONAL_SYNONYMS = {
        'elevi': ['studenți', 'cursanți', 'școlarați', 'copii', 'tineri'],
        'profesor': ['cadru didactic', 'învățător', 'educator', 'dascăl', 'mentor'],
        'învățare': ['educație', 'instruire', 'pregătire', 'formare', 'dezvoltare'],
        'școală': ['instituție educațională', 'unitate școlară', 'liceu', 'gimnaziu'],
        'cunoștințe': ['informații', 'noțiuni', 'concepte', 'știință', 'erudiție'],
        'metodă': ['tehnică', 'procedură', 'abordare', 'strategie', 'mod'],
        'evaluare': ['notare', 'apreciere', 'verificare', 'testare', 'măsurare'],
        'comportament': ['atitudine', 'conduită', 'ținută', 'manifestare'],
        'dezvoltare': ['creștere', 'evoluție', 'progres', 'maturizare', 'formare'],
        'comunicare': ['dialog', 'interacțiune', 'schimb', 'conversație', 'discuție']
    }
    
    CONTEXTUAL_TERMS = {
        'climat': ['atmosferă', 'mediu', 'ambianță', 'context', 'cadru'],
        'prietenos': ['pozitiv', 'plăcut', 'primitor', 'deschis', 'călduros'],
        'relații': ['legături', 'conexiuni', 'rapoarte', 'interacțiuni'],
        'motivație': ['interes', 'dorință', 'entuziasm', 'angajament'],
        'performanță': ['rezultate', 'realizări', 'succese', 'progres']
    }


@dataclass(frozen=True)
class CrossLingualSystemConfig:
    """Main configuration for the entire cross-lingual system"""
    similarity_thresholds: SimilarityThresholds = SimilarityThresholds()
    cross_lingual_weights: CrossLingualWeights = CrossLingualWeights()
    cache_config: CacheConfiguration = CacheConfiguration()
    translation_config: TranslationConfiguration = TranslationConfiguration()
    query_processing_config: QueryProcessingConfiguration = QueryProcessingConfiguration()
