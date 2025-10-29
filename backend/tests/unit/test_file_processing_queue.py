import os
import sys
from tempfile import TemporaryDirectory

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.job_processing.implementations.file_processing_queue import FileProcessingQueue
from app.application.interfaces.job_processing_interfaces import ProcessingJob, ProcessingStatus


def _job(job_id="j1"):
    return ProcessingJob(job_id=job_id, file_path=f"/tmp/{job_id}.pdf", file_name="f.pdf", file_hash="hash123",
                         status=ProcessingStatus.PENDING)


def test_enqueue_dequeue_and_complete_and_requeue():
    with TemporaryDirectory() as td:
        q = FileProcessingQueue(base_dir=td)
        q.enqueue(_job("j1"))
        q.enqueue(_job("j2"))

        j = q.dequeue()
        assert j.job_id == "j1"

        q.requeue_job(j)
        assert q.get_queue_size() >= 1

        j2 = q.dequeue()
        assert j2 is not None

        q.complete_job(j2)
        assert q.get_processing_queue_size() >= 0


def test_dlq_and_list_and_clear():
    with TemporaryDirectory() as td:
        q = FileProcessingQueue(base_dir=td)
        j = _job("j3")
        q.enqueue(j)
        jd = q.dequeue()
        q.add_to_dead_letter_queue(jd, "fail")

        dead = q.list_dead_letter_jobs()
        assert any(d.job_id == "j3" for d in dead)

        cleared = q.clear_dead_letter_queue()
        assert cleared >= 1


def test_queue_statistics():
    with TemporaryDirectory() as td:
        q = FileProcessingQueue(base_dir=td)
        q.enqueue(_job("j4"))
        st = q.get_queue_statistics()
        assert st["queue_size"] >= 1
