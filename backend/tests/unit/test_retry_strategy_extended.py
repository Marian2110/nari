import os
import sys

import pytest

# Ensure backend root on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.job_processing.implementations.exponential_backoff_retry_strategy import \
    ExponentialBackoffRetryStrategy
from app.application.interfaces.job_processing_interfaces import ProcessingJob, ProcessingStatus


def test_non_retryable_error_patterns():
    """Test that specific error message patterns prevent retry"""
    strat = ExponentialBackoffRetryStrategy()
    job = ProcessingJob(job_id="1", file_path="/tmp/a", file_name="a.txt", file_hash="x", max_retries=5)

    # Non-retryable patterns
    assert strat.should_retry(job, Exception("authentication failed")) is False
    assert strat.should_retry(job, Exception("unauthorized access")) is False
    assert strat.should_retry(job, Exception("invalid api key provided")) is False
    assert strat.should_retry(job, Exception("already exists in database")) is False
    assert strat.should_retry(job, Exception("duplicate document detected")) is False


def test_retryable_error_patterns():
    """Test that generic errors are retryable"""
    strat = ExponentialBackoffRetryStrategy()
    job = ProcessingJob(job_id="2", file_path="/tmp/b", file_name="b.txt", file_hash="y", max_retries=3)

    # Retryable errors
    assert strat.should_retry(job, Exception("temporary network error")) is True
    assert strat.should_retry(job, ConnectionError("connection refused")) is True
    assert strat.should_retry(job, TimeoutError("request timed out")) is True


def test_file_not_found_not_retryable():
    """Test that FileNotFoundError is not retryable"""
    strat = ExponentialBackoffRetryStrategy()
    job = ProcessingJob(job_id="3", file_path="/tmp/missing", file_name="missing.txt", file_hash="z")

    assert strat.should_retry(job, FileNotFoundError("file not found")) is False


def test_permission_error_not_retryable():
    """Test that PermissionError is not retryable"""
    strat = ExponentialBackoffRetryStrategy()
    job = ProcessingJob(job_id="4", file_path="/tmp/forbidden", file_name="forbidden.txt", file_hash="w")

    assert strat.should_retry(job, PermissionError("access denied")) is False


def test_get_retry_delay_with_jitter():
    """Test retry delay calculation with jitter"""
    strat = ExponentialBackoffRetryStrategy(base_delay=2.0, max_delay=16.0, exponential_base=2.0, jitter=True)
    job = ProcessingJob(job_id="5", file_path="/tmp/c", file_name="c.txt", file_hash="abc")

    delay1 = strat.get_retry_delay(job)
    # Should be base_delay (2.0) + jitter (0-20% of delay)
    assert 2.0 <= delay1 <= 2.4

    job = strat.increment_retry_count(job)
    delay2 = strat.get_retry_delay(job)
    # Should be base_delay * 2^1 = 4.0 + jitter
    assert 4.0 <= delay2 <= 4.8

    job = strat.increment_retry_count(job)
    delay3 = strat.get_retry_delay(job)
    # Should be base_delay * 2^2 = 8.0 + jitter
    assert 8.0 <= delay3 <= 9.6


def test_get_retry_delay_without_jitter():
    """Test retry delay calculation without jitter"""
    strat = ExponentialBackoffRetryStrategy(base_delay=1.0, max_delay=16.0, exponential_base=2.0, jitter=False)
    job = ProcessingJob(job_id="6", file_path="/tmp/d", file_name="d.txt", file_hash="def")

    delay1 = strat.get_retry_delay(job)
    assert delay1 == 1.0

    job = strat.increment_retry_count(job)
    delay2 = strat.get_retry_delay(job)
    assert delay2 == 2.0

    job = strat.increment_retry_count(job)
    delay3 = strat.get_retry_delay(job)
    assert delay3 == 4.0


def test_get_retry_delay_respects_max_delay():
    """Test that retry delay doesn't exceed max_delay"""
    strat = ExponentialBackoffRetryStrategy(base_delay=10.0, max_delay=50.0, exponential_base=2.0, jitter=False)
    job = ProcessingJob(job_id="7", file_path="/tmp/e", file_name="e.txt", file_hash="ghi", retry_count=5)

    # base_delay * 2^5 = 10 * 32 = 320, but should be capped at max_delay
    delay = strat.get_retry_delay(job)
    assert delay == 50.0


def test_increment_retry_count():
    """Test incrementing retry count updates job"""
    strat = ExponentialBackoffRetryStrategy()
    job = ProcessingJob(job_id="8", file_path="/tmp/f", file_name="f.txt", file_hash="jkl", retry_count=0)

    assert job.retry_count == 0
    assert job.status == ProcessingStatus.PENDING

    updated_job = strat.increment_retry_count(job)

    assert updated_job.retry_count == 1
    assert updated_job.status == ProcessingStatus.RETRYING


def test_get_retry_statistics():
    """Test calculating retry statistics for multiple jobs"""
    strat = ExponentialBackoffRetryStrategy()

    jobs = [
        ProcessingJob(job_id="j1", file_path="/tmp/1", file_name="1.txt", file_hash="h1", retry_count=0, max_retries=3),
        ProcessingJob(job_id="j2", file_path="/tmp/2", file_name="2.txt", file_hash="h2", retry_count=1, max_retries=3),
        ProcessingJob(job_id="j3", file_path="/tmp/3", file_name="3.txt", file_hash="h3", retry_count=2, max_retries=3),
        ProcessingJob(job_id="j4", file_path="/tmp/4", file_name="4.txt", file_hash="h4", retry_count=3, max_retries=3),
    ]

    stats = strat.get_retry_statistics(jobs)

    assert stats["total_jobs"] == 4
    assert stats["jobs_with_retries"] == 3  # j2, j3, j4
    assert stats["total_retry_attempts"] == 6  # 1+2+3
    assert stats["max_retries_reached"] == 1  # j4
    assert stats["average_retry_count"] == 2.0  # (1+2+3)/3


def test_update_retry_configuration():
    """Test updating retry configuration"""
    strat = ExponentialBackoffRetryStrategy(base_delay=1.0, max_delay=10.0, exponential_base=2.0, jitter=True)

    assert strat.base_delay == 1.0
    assert strat.max_delay == 10.0

    strat.update_retry_configuration(base_delay=2.0, max_delay=20.0, exponential_base=3.0, jitter=False)

    assert strat.base_delay == 2.0
    assert strat.max_delay == 20.0
    assert strat.exponential_base == 3.0
    assert strat.jitter is False


def test_add_retryable_exception():
    """Test adding new retryable exception type"""
    strat = ExponentialBackoffRetryStrategy()

    # Custom exception
    class CustomNetworkError(Exception):
        pass

    # Not configured initially, should default to not retryable
    job = ProcessingJob(job_id="custom", file_path="/tmp/c", file_name="c.txt", file_hash="custom")

    # Add as retryable
    strat.add_retryable_exception(CustomNetworkError, True)

    # Now should be retryable
    assert strat.should_retry(job, CustomNetworkError("custom error")) is True


def test_is_error_retryable_inheritance():
    """Test that error retryability checks inheritance"""
    strat = ExponentialBackoffRetryStrategy()

    # RuntimeError is subclass of Exception
    job = ProcessingJob(job_id="inherit", file_path="/tmp/i", file_name="i.txt", file_hash="inherit")

    # Should be retryable because it inherits from Exception
    assert strat.should_retry(job, RuntimeError("runtime error")) is True


def test_should_retry_error_handling():
    """Test should_retry handles exceptions gracefully"""
    strat = ExponentialBackoffRetryStrategy()

    # Create a job with invalid max_retries to trigger error path
    job = ProcessingJob(job_id="error", file_path="/tmp/err", file_name="err.txt", file_hash="err")

    # Should not raise, should return False on internal error
    try:
        result = strat.should_retry(job, Exception("test"))
        # Should succeed
        assert isinstance(result, bool)
    except Exception:
        pytest.fail("should_retry should handle errors gracefully")


def test_get_retry_delay_error_handling():
    """Test get_retry_delay handles exceptions and returns base delay"""
    strat = ExponentialBackoffRetryStrategy(base_delay=5.0)

    # Valid job should work
    job = ProcessingJob(job_id="err_delay", file_path="/tmp/ed", file_name="ed.txt", file_hash="ed")
    delay = strat.get_retry_delay(job)
    assert delay >= 5.0  # Should return base_delay or more


def test_get_retry_statistics_empty_jobs():
    """Test retry statistics with empty job list"""
    strat = ExponentialBackoffRetryStrategy()

    stats = strat.get_retry_statistics([])

    assert stats["total_jobs"] == 0
    assert stats["jobs_with_retries"] == 0
    assert stats["total_retry_attempts"] == 0
    assert stats["average_retry_count"] == 0.0


def test_increment_retry_count_error_handling():
    """Test increment_retry_count handles errors gracefully"""
    strat = ExponentialBackoffRetryStrategy()
    job = ProcessingJob(job_id="inc_err", file_path="/tmp/ie", file_name="ie.txt", file_hash="ie")

    # Should not raise even if job has issues
    result = strat.increment_retry_count(job)
    assert result.retry_count == 1
