"""
SOLID Job Processing Factory - Creates all job processing components with dependency injection
"""

import logging
import redis
from pathlib import Path
from typing import Dict, Any

from app.application.interfaces.job_processing_interfaces import (
    IResilientDocumentProcessor, IJobManager, IProcessingCache, 
    IProcessingQueue, IRetryStrategy
)
from app.application.interfaces.document_processing import IDocumentManagementService

# Import concrete implementations
from .implementations.redis_job_manager import RedisJobManager
from .implementations.redis_processing_cache import RedisProcessingCache
from .implementations.file_processing_queue import FileProcessingQueue
from .implementations.exponential_backoff_retry_strategy import ExponentialBackoffRetryStrategy
from .resilient_document_processor import ResilientDocumentProcessor

logger = logging.getLogger(__name__)


class JobProcessingFactory:
    """
    Factory for creating SOLID job processing components with dependency injection.
    
    Follows Factory pattern and Dependency Inversion Principle.
    Uses caching to avoid recreating expensive components.
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        Initialize factory with configuration.
        
        Args:
            config: Configuration dictionary
        """
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        
        # Component cache to avoid recreation
        self._job_manager_cache = None
        self._processing_cache_cache = None
        self._processing_queue_cache = None
        self._retry_strategy_cache = None
        self._resilient_processor_cache = None
        
        # Default configuration
        self._set_default_config()
        
        logger.info("🏭 JobProcessingFactory initialized with component caching")
    
    def _set_default_config(self):
        """Set default configuration values."""
        defaults = {
            'redis': {
                'host': 'localhost',
                'port': 6379,
                'db': 0,
                'password': None,
                'socket_timeout': 5,
                'socket_connect_timeout': 5,
                'health_check_interval': 30
            },
            'cache': {
                'ttl_seconds': 86400,  # 24 hours
                'chunk_prefix': 'doc_chunks',
                'embedding_prefix': 'doc_embeddings'
            },
            'queue': {
                'data_dir': './data/job_processing',
                'queue_file': 'processing_queue.json',
                'dead_letter_file': 'dead_letter_queue.json',
                'backup_enabled': True
            },
            'retry': {
                'base_delay': 1.0,
                'max_delay': 300.0,
                'max_retries': 3,
                'backoff_multiplier': 2.0,
                'jitter_factor': 0.1,
                'retryable_exceptions': [
                    'ConnectionError', 
                    'TimeoutError', 
                    'TemporaryFailure'
                ]
            },
            'jobs': {
                'key_prefix': 'job',
                'stats_key': 'job_stats'
            }
        }
        
        # Merge with provided config
        for key, value in defaults.items():
            if key not in self.config:
                self.config[key] = value
            elif isinstance(value, dict):
                for subkey, subvalue in value.items():
                    if subkey not in self.config[key]:
                        self.config[key][subkey] = subvalue
    
    def create_redis_connection(self) -> redis.Redis:
        """
        Create Redis connection with configuration.
        
        Returns:
            Configured Redis connection
        """
        try:
            redis_config = self.config['redis']
            
            connection = redis.Redis(
                host=redis_config['host'],
                port=redis_config['port'],
                db=redis_config['db'],
                password=redis_config.get('password'),
                socket_timeout=redis_config.get('socket_timeout', 5),
                socket_connect_timeout=redis_config.get('socket_connect_timeout', 5),
                health_check_interval=redis_config.get('health_check_interval', 30),
                decode_responses=True
            )
            
            # Test connection
            connection.ping()
            logger.info("✅ Redis connection established successfully")
            
            return connection
            
        except Exception as e:
            logger.error(f"❌ Failed to create Redis connection: {e}")
            raise
    
    def create_job_manager(self, redis_connection: redis.Redis = None) -> IJobManager:
        """
        Create job manager implementation with caching.
        
        Args:
            redis_connection: Optional Redis connection (will create if None)
            
        Returns:
            Cached job manager implementation
        """
        if self._job_manager_cache is not None:
            logger.debug("💼 Using cached job manager")
            return self._job_manager_cache
            
        try:
            # Use Redis cache service instead of direct connection
            from app.infrastructure.cache.redis_cache_service import get_redis_cache
            redis_cache = get_redis_cache()
            
            self._job_manager_cache = RedisJobManager(
                redis_cache=redis_cache
            )
            
            logger.info("✅ Job manager created and cached successfully")
            return self._job_manager_cache
            
        except Exception as e:
            logger.error(f"❌ Failed to create job manager: {e}")
            raise
    
    def create_processing_cache(self, redis_connection: redis.Redis = None) -> IProcessingCache:
        """
        Create processing cache implementation with caching.
        
        Args:
            redis_connection: Optional Redis connection (will create if None)
            
        Returns:
            Cached processing cache implementation
        """
        if self._processing_cache_cache is not None:
            logger.debug("💼 Using cached processing cache")
            return self._processing_cache_cache
            
        try:
            # Use Redis cache service instead of direct connection
            from app.infrastructure.cache.redis_cache_service import get_redis_cache
            redis_cache = get_redis_cache()
            
            cache_config = self.config['cache']
            
            self._processing_cache_cache = RedisProcessingCache(
                redis_cache=redis_cache,
                default_ttl=cache_config['ttl_seconds']
            )
            
            logger.info("✅ Processing cache created and cached successfully")
            return self._processing_cache_cache
            
        except Exception as e:
            logger.error(f"❌ Failed to create processing cache: {e}")
            raise
    
    def create_processing_queue(self) -> IProcessingQueue:
        """
        Create processing queue implementation with caching.
        
        Returns:
            Cached processing queue implementation
        """
        if self._processing_queue_cache is not None:
            logger.debug("💼 Using cached processing queue")
            return self._processing_queue_cache
            
        try:
            queue_config = self.config['queue']
            
            # Ensure data directory exists
            data_dir = Path(queue_config['data_dir'])
            data_dir.mkdir(parents=True, exist_ok=True)
            
            self._processing_queue_cache = FileProcessingQueue(
                base_dir=str(data_dir)
            )
            
            logger.info("✅ Processing queue created and cached successfully")
            return self._processing_queue_cache
            
        except Exception as e:
            logger.error(f"❌ Failed to create processing queue: {e}")
            raise
    
    def create_retry_strategy(self) -> IRetryStrategy:
        """
        Create retry strategy implementation with caching.
        
        Returns:
            Cached retry strategy implementation
        """
        if self._retry_strategy_cache is not None:
            logger.debug("💼 Using cached retry strategy")
            return self._retry_strategy_cache
            
        try:
            retry_config = self.config['retry']
            
            self._retry_strategy_cache = ExponentialBackoffRetryStrategy(
                base_delay=retry_config['base_delay'],
                max_delay=retry_config['max_delay'],
                exponential_base=retry_config['backoff_multiplier'],
                jitter=True
            )
            
            logger.info("✅ Retry strategy created and cached successfully")
            return self._retry_strategy_cache
            
        except Exception as e:
            logger.error(f"❌ Failed to create retry strategy: {e}")
            raise
    
    def create_resilient_processor(self, document_service: IDocumentManagementService) -> IResilientDocumentProcessor:
        """
        Create complete resilient document processor with all dependencies and caching.
        
        Args:
            document_service: Document management service to wrap
            
        Returns:
            Cached resilient document processor (Note: same document_service instance assumed)
        """
        # Check if we have a cached processor
        if self._resilient_processor_cache is not None:
            logger.debug("💼 Using cached resilient document processor")
            return self._resilient_processor_cache
            
        try:
            logger.info("🏗️ Creating resilient document processor with all dependencies...")
            
            # Create all dependencies using the factory methods (now all cached)
            job_manager = self.create_job_manager()
            processing_cache = self.create_processing_cache()
            processing_queue = self.create_processing_queue()
            retry_strategy = self.create_retry_strategy()
            
            # Create the resilient processor with dependency injection
            self._resilient_processor_cache = ResilientDocumentProcessor(
                job_manager=job_manager,
                processing_cache=processing_cache,
                processing_queue=processing_queue,
                retry_strategy=retry_strategy,
                document_service=document_service
            )
            
            logger.info("✅ Resilient document processor created and cached successfully with all SOLID dependencies")
            return self._resilient_processor_cache
            
        except Exception as e:
            logger.error(f"❌ Failed to create resilient document processor: {e}")
            raise
    
    def get_configuration(self) -> Dict[str, Any]:
        """
        Get current factory configuration.
        
        Returns:
            Current configuration
        """
        return self.config.copy()
    
    def update_configuration(self, new_config: Dict[str, Any]) -> None:
        """
        Update factory configuration.
        
        Args:
            new_config: New configuration to merge
        """
        try:
            # Deep merge configuration
            def deep_merge(base: dict, update: dict) -> dict:
                for key, value in update.items():
                    if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                        deep_merge(base[key], value)
                    else:
                        base[key] = value
                return base
            
            deep_merge(self.config, new_config)
            logger.info("✅ Factory configuration updated successfully")
            
        except Exception as e:
            logger.error(f"❌ Failed to update configuration: {e}")
            raise
    
    def validate_configuration(self) -> Dict[str, Any]:
        """
        Validate current configuration and return validation report.
        
        Returns:
            Validation report
        """
        try:
            validation_report = {
                "valid": True,
                "warnings": [],
                "errors": [],
                "recommendations": []
            }
            
            # Check Redis configuration
            redis_config = self.config.get('redis', {})
            if not redis_config.get('host'):
                validation_report["errors"].append("Redis host is required")
                validation_report["valid"] = False
            
            # Check retry configuration
            retry_config = self.config.get('retry', {})
            if retry_config.get('max_retries', 0) < 0:
                validation_report["warnings"].append("max_retries should be >= 0")
            
            if retry_config.get('base_delay', 0) <= 0:
                validation_report["warnings"].append("base_delay should be > 0")
            
            # Check queue configuration
            queue_config = self.config.get('queue', {})
            data_dir = queue_config.get('data_dir')
            if data_dir:
                try:
                    Path(data_dir).mkdir(parents=True, exist_ok=True)
                except Exception as e:
                    validation_report["errors"].append(f"Cannot create queue data directory: {e}")
                    validation_report["valid"] = False
            
            # Recommendations
            cache_config = self.config.get('cache', {})
            if cache_config.get('ttl_seconds', 0) < 3600:
                validation_report["recommendations"].append("Consider increasing cache TTL for better performance")
            
            logger.info(f"✅ Configuration validation completed - Valid: {validation_report['valid']}")
            return validation_report
            
        except Exception as e:
            logger.error(f"❌ Error validating configuration: {e}")
            return {
                "valid": False,
                "errors": [str(e)],
                "warnings": [],
                "recommendations": []
            }
