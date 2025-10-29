"""Auto-cleanup manager for processing jobs"""
import asyncio
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

# Auto-cleanup configuration
AUTO_CLEANUP_ENABLED = True
AUTO_CLEANUP_INTERVAL_HOURS = 1  # Cleanup jobs older than 1 hour
AUTO_CLEANUP_CHECK_INTERVAL_SECONDS = 30  # Check every 30 seconds


class AutoCleanupManager:
    """Singleton class to manage auto-cleanup task state"""
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.task_started = False
            cls._instance.stop_event = None
            cls._instance.task_reference = None
        return cls._instance

    def start_task(self, processing_jobs: dict):
        """Start the auto-cleanup task"""
        if not self.task_started and AUTO_CLEANUP_ENABLED:
            self.stop_event = asyncio.Event()

            try:
                loop = asyncio.get_event_loop()
                self.task_reference = loop.create_task(self._cleanup_periodically(processing_jobs))
                self.task_started = True
                logger.info(
                    f"Started auto-cleanup task for jobs older than {AUTO_CLEANUP_INTERVAL_HOURS} hour(s) (checking every {AUTO_CLEANUP_CHECK_INTERVAL_SECONDS}s)")
            except Exception as e:
                logger.error(f"Failed to start auto-cleanup task: {e}")
                self.reset_state()

    def stop_task(self):
        """Stop the auto-cleanup task gracefully"""
        if self.stop_event and not self.stop_event.is_set():
            self.stop_event.set()
            logger.info("Auto-cleanup task stop requested")

        if self.task_reference and not self.task_reference.done():
            self.task_reference.cancel()
            logger.info("Auto-cleanup task cancelled")

        self.reset_state()

    def reset_state(self):
        """Reset all state variables"""
        self.task_started = False
        self.stop_event = None
        self.task_reference = None

    async def _cleanup_periodically(self, processing_jobs: dict):
        """Background task that runs periodically to clean up old completed jobs"""
        logger.info("Auto-cleanup task started")

        try:
            while self.stop_event and not self.stop_event.is_set():
                try:
                    # Wait for the check interval or stop event
                    await asyncio.wait_for(
                        self.stop_event.wait(),
                        timeout=AUTO_CLEANUP_CHECK_INTERVAL_SECONDS
                    )
                    # If we reach here, stop event was set
                    break
                except asyncio.TimeoutError:
                    # Timeout reached, continue with cleanup
                    pass

                # Get current time
                now = datetime.now(timezone.utc)
                jobs_to_remove = []

                # Find jobs older than cleanup interval
                for job_id, job_info in processing_jobs.items():
                    if job_info["status"] in ["completed", "failed"]:
                        completed_at = job_info.get("completed_at")
                        if completed_at:
                            try:
                                completed_time = datetime.fromisoformat(completed_at.replace("Z", "+00:00"))
                                age_hours = (now - completed_time).total_seconds() / 3600

                                if age_hours >= AUTO_CLEANUP_INTERVAL_HOURS:
                                    jobs_to_remove.append(job_id)
                            except Exception as e:
                                logger.warning(f"Failed to parse completion time for job {job_id}: {e}")
                                # If we can't parse the time, clean up jobs older than 24 hours from start
                                started_at = job_info.get("started_at")
                                if started_at:
                                    try:
                                        started_time = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
                                        age_hours = (now - started_time).total_seconds() / 3600
                                        if age_hours >= 24:  # Clean up very old jobs
                                            jobs_to_remove.append(job_id)
                                    except Exception:
                                        jobs_to_remove.append(job_id)  # Clean up if we can't parse anything

                # Remove old jobs
                if jobs_to_remove:
                    for job_id in jobs_to_remove:
                        job_status = processing_jobs[job_id].get("status", "unknown")
                        del processing_jobs[job_id]
                        logger.info(f"Auto-cleaned up {job_status} job {job_id}")

                    logger.info(f"Auto-cleanup completed: removed {len(jobs_to_remove)} old jobs")
                else:
                    logger.debug("Auto-cleanup: no old jobs to remove")

        except asyncio.CancelledError:
            logger.info("Auto-cleanup task cancelled gracefully")
        except Exception as e:
            logger.error(f"Auto-cleanup task failed with unexpected error: {e}")
        finally:
            logger.info("Auto-cleanup task terminated")


# Create singleton instance
cleanup_manager = AutoCleanupManager()


def start_auto_cleanup_task(processing_jobs: dict):
    """Start the auto-cleanup task if not already started"""
    cleanup_manager.start_task(processing_jobs)


def stop_auto_cleanup_task():
    """Stop the auto-cleanup task gracefully"""
    cleanup_manager.stop_task()
