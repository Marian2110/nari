import os
import sys

# Ensure backend root on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.job_processing.implementations.exponential_backoff_retry_strategy import \
    ExponentialBackoffRetryStrategy
from app.application.interfaces.job_processing_interfaces import ProcessingJob


def test_exponential_backoff_retry_delays_increase():
    strat = ExponentialBackoffRetryStrategy(base_delay=1.0, max_delay=8.0, exponential_base=2.0, jitter=True)
    job = ProcessingJob(job_id="1", file_path="/tmp/a", file_name="a", file_hash="x")

    d1 = strat.get_retry_delay(job)
    job = strat.increment_retry_count(job)
    d2 = strat.get_retry_delay(job)
    job = strat.increment_retry_count(job)
    d3 = strat.get_retry_delay(job)

    assert 0.5 <= d1 <= 1.5
    assert d2 > d1 and d3 > d2 and d3 <= 8.0


def test_should_retry_until_max(monkeypatch):
    strat = ExponentialBackoffRetryStrategy(base_delay=1.0, max_delay=8.0, exponential_base=2.0, jitter=False)
    job = ProcessingJob(job_id="1", file_path="/tmp/a", file_name="a", file_hash="x", max_retries=2)

    assert strat.should_retry(job, Exception("err")) is True
    job = strat.increment_retry_count(job)
    assert strat.should_retry(job, Exception("err")) is True
    job = strat.increment_retry_count(job)
    assert strat.should_retry(job, Exception("err")) is False
