import os
import sys
from unittest.mock import Mock

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.job_processing.job_processing_factory import JobProcessingFactory
from app.application.services.resilient_document_service import ResilientDocumentService


def test_job_processing_factory_caching_and_validation(tmp_path):
    cfg = {
        'queue': {'data_dir': str(tmp_path / 'qp')},
        'retry': {'base_delay': 1.0, 'max_delay': 10.0, 'backoff_multiplier': 2.0, 'max_retries': 2},
        'cache': {'ttl_seconds': 60},
        'redis': {'host': 'localhost', 'port': 6379, 'db': 0},
    }
    f = JobProcessingFactory(cfg)

    # Cached components
    jm1 = f.create_job_manager();
    jm2 = f.create_job_manager();
    assert jm1 is jm2
    pc1 = f.create_processing_cache();
    pc2 = f.create_processing_cache();
    assert pc1 is pc2
    pq1 = f.create_processing_queue();
    pq2 = f.create_processing_queue();
    assert pq1 is pq2
    rs1 = f.create_retry_strategy();
    rs2 = f.create_retry_strategy();
    assert rs1 is rs2

    # Validate/update config
    rep = f.validate_configuration()
    assert rep["valid"] is True
    f.update_configuration({'retry': {'max_retries': 5}})
    rep2 = f.validate_configuration();
    assert rep2["valid"] is True


def test_resilient_document_service_get_stats_and_cleanup(monkeypatch, tmp_path):
    base = Mock()

    # Fake factory that returns simple processor
    class FakeProcessor:
        def get_processing_statistics(self):
            return {
                'service_health': {'cache_available': True},
                'cache_management': {'total_keys': 3, 'memory_usage': '1MB'},
                'queue_management': {'queue_length': 1, 'dlq_length': 0},
            }

        def retry_failed_jobs(self):
            return {'processed': 1, 'failed': 0, 'queued': 0}

    class FakeFactory(JobProcessingFactory):
        def __init__(self):
            pass

        def create_resilient_processor(self, document_service):
            return FakeProcessor()

        def create_processing_cache(self):
            class XX:
                def cleanup_expired_data(self):
                    return 0

            return XX()

        def create_processing_queue(self):
            class QQ:
                def cleanup(self, days):
                    return True

            return QQ()

    svc = ResilientDocumentService(base_service=base, factory=FakeFactory())
    st = svc.get_processing_stats()
    assert st["cache_connected"] is True and st["queued_jobs"] == 1
    assert svc.process_retry_queue()["processed"] == 1
    assert svc.cleanup_old_cache(7) is True
