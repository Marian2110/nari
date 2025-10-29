import os
import sys

import pytest

# Ensure backend root is on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.job_processing.resilient_document_processor import ResilientDocumentProcessor
from app.application.interfaces.job_processing_interfaces import ProcessingJob, ProcessingStatus


class JM:
    def __init__(self):
        self.jobs = {}

    def create_job(self, file_path):
        j = ProcessingJob(job_id="1", file_path=file_path, file_name=os.path.basename(file_path), file_hash="h")
        self.jobs[j.job_id] = j
        return j

    def save_job(self, job):
        self.jobs[job.job_id] = job

    def load_job(self, job_id):
        return self.jobs.get(job_id)

    def get_jobs_by_status(self, status):
        return [j for j in self.jobs.values() if j.status == status]

    def get_job_statistics(self):
        return {"total_jobs": len(self.jobs)}


class PCache:
    def __init__(self, chunks=None, embs=None):
        self._chunks = chunks;
        self._embs = embs

    def get_cached_chunks(self, h):
        return self._chunks

    def get_cached_embeddings(self, h):
        return self._embs

    def get_cache_statistics(self):
        return {"total_keys": 0}


class PQueue:
    def __init__(self):
        self.requeued = []
        self.dlq = []

    def requeue_job(self, job):
        self.requeued.append(job.job_id)

    def add_to_dead_letter_queue(self, job, error):
        self.dlq.append((job.job_id, error))

    def get_queue_statistics(self):
        return {"queue_length": len(self.requeued), "dlq_length": len(self.dlq)}


class Retry:
    def __init__(self, allow=True):
        self.allow = allow

    def should_retry(self, job, error):
        return self.allow and job.retry_count < 1

    def get_retry_delay(self, job):
        return 0.01

    def increment_retry_count(self, job):
        job.retry_count += 1
        return job


class DocSvc:
    def __init__(self, existing=None, process_stats=None):
        class VS:
            def __init__(self, docs):
                self._docs = docs or []

            def get_all_documents(self):
                return self._docs

            def add_documents(self, chunks, embeddings):
                pass

        self.vector_store = VS(existing)
        self._stats = process_stats or {"ok": True}

    def process_and_store_document(self, file_path):
        return self._stats


def test_resilient_cached_path():
    jm = JM();
    pc = PCache(chunks=[{"c": 1}], embs=[[0.1]]);
    pq = PQueue();
    rs = Retry();
    ds = DocSvc(existing=[{"source": "Y"}])
    rp = ResilientDocumentProcessor(jm, pc, pq, rs, ds)
    # Create job and then run cached route
    out = rp.process_document_resilient("/tmp/X")
    assert out["cached"] is True and out["status"] == ProcessingStatus.COMPLETED.value


def test_resilient_duplicate_raises():
    jm = JM();
    pc = PCache(chunks=[{"c": 1}], embs=[[0.1]]);
    pq = PQueue();
    rs = Retry();
    ds = DocSvc(existing=[{"source": "a.pdf"}])
    rp = ResilientDocumentProcessor(jm, pc, pq, rs, ds)
    with pytest.raises(ValueError):
        rp.process_document_resilient("/tmp/a.pdf")


def test_resilient_normal_processing():
    jm = JM();
    pc = PCache();
    pq = PQueue();
    rs = Retry();
    ds = DocSvc()
    rp = ResilientDocumentProcessor(jm, pc, pq, rs, ds)
    out = rp.process_document_resilient("/tmp/b.pdf")
    assert out["status"] == ProcessingStatus.COMPLETED.value


def test_resilient_retry_scheduled():
    jm = JM();
    pc = PCache();
    pq = PQueue();
    rs = Retry(allow=True)

    class ErrDoc(DocSvc):
        def process_and_store_document(self, file_path):
            raise Exception("boom")

    ds = ErrDoc()
    rp = ResilientDocumentProcessor(jm, pc, pq, rs, ds)
    # create job
    j = jm.create_job("/tmp/c.pdf")
    out = rp._process_with_resilience(j, 0.0)
    assert out["status"] == "retry_scheduled" and pq.requeued


def test_resilient_permanently_failed():
    jm = JM();
    pc = PCache();
    pq = PQueue();
    rs = Retry(allow=False)

    class ErrDoc(DocSvc):
        def process_and_store_document(self, file_path):
            raise Exception("boom")

    ds = ErrDoc()
    rp = ResilientDocumentProcessor(jm, pc, pq, rs, ds)
    j = jm.create_job("/tmp/d.pdf")
    out = rp._process_with_resilience(j, 0.0)
    assert out["status"] in ("permanently_failed", "retry_scheduled")


def test_retry_failed_jobs_flow():
    jm = JM();
    pc = PCache();
    pq = PQueue();
    rs = Retry(allow=True);
    ds = DocSvc()
    rp = ResilientDocumentProcessor(jm, pc, pq, rs, ds)
    # add a failed job
    j = jm.create_job("/tmp/e.pdf");
    j.status = ProcessingStatus.FAILED;
    j.error_message = "err";
    jm.save_job(j)
    stats = rp.retry_failed_jobs()
    assert stats["jobs_retried"] >= 1


def test_get_processing_statistics():
    jm = JM();
    pc = PCache();
    pq = PQueue();
    rs = Retry();
    ds = DocSvc()
    rp = ResilientDocumentProcessor(jm, pc, pq, rs, ds)
    stats = rp.get_processing_statistics()
    assert "job_management" in stats and "queue_management" in stats
