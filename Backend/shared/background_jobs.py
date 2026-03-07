"""
Background Job Processing System

Provides a robust background job processing system with scheduling,
retries, priorities, and monitoring.

Features:
- Job scheduling (immediate, delayed, recurring)
- Priority-based execution
- Automatic retries with exponential backoff
- Job status tracking
- Concurrent job execution
- Job cancellation
- Metrics and monitoring

Usage:
    from Backend.shared.background_jobs import JobScheduler, Job, JobPriority

    # Create scheduler
    scheduler = JobScheduler(max_workers=5)
    await scheduler.start()

    # Define job function
    async def send_email(user_id: int, subject: str):
        # Send email logic
        pass

    # Schedule immediate job
    job = await scheduler.schedule_job(
        func=send_email,
        args=(123, "Welcome!"),
        priority=JobPriority.HIGH,
    )

    # Schedule delayed job
    job = await scheduler.schedule_job(
        func=send_email,
        args=(456, "Reminder"),
        delay_seconds=3600,  # 1 hour
    )

    # Schedule recurring job
    job = await scheduler.schedule_recurring_job(
        func=cleanup_old_data,
        interval_seconds=86400,  # Daily
    )

    # Stop scheduler
    await scheduler.stop()
"""

import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set

logger = logging.getLogger(__name__)


class JobStatus(str, Enum):
    """Job execution status"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"


class JobPriority(int, Enum):
    """Job priority levels"""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class JobConfig:
    """Job configuration"""
    max_retries: int = 3
    retry_delay: float = 1.0  # Base delay in seconds
    retry_backoff_multiplier: float = 2.0
    timeout: Optional[float] = None  # Job timeout in seconds
    priority: JobPriority = JobPriority.NORMAL


@dataclass
class Job:
    """Background job"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    func: Callable = None
    args: tuple = field(default_factory=tuple)
    kwargs: Dict[str, Any] = field(default_factory=dict)
    config: JobConfig = field(default_factory=JobConfig)
    
    status: JobStatus = JobStatus.PENDING
    created_at: datetime = field(default_factory=datetime.utcnow)
    scheduled_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    retry_count: int = 0
    last_error: Optional[str] = None
    result: Any = None
    
    # Recurring job settings
    is_recurring: bool = False
    interval_seconds: Optional[float] = None
    next_run_at: Optional[datetime] = None


@dataclass
class JobMetrics:
    """Job scheduler metrics"""
    total_jobs_scheduled: int = 0
    total_jobs_completed: int = 0
    total_jobs_failed: int = 0
    total_jobs_cancelled: int = 0
    jobs_pending: int = 0
    jobs_running: int = 0
    active_workers: int = 0
    average_execution_time: float = 0.0


class JobScheduler:
    """
    Background job scheduler with priority queue and retry logic
    
    Manages background job execution with configurable concurrency,
    priorities, retries, and scheduling.
    """

    def __init__(self, max_workers: int = 10):
        """
        Initialize job scheduler
        
        Args:
            max_workers: Maximum concurrent workers
        """
        self.max_workers = max_workers
        
        self.jobs: Dict[str, Job] = {}
        self.pending_jobs: asyncio.PriorityQueue = asyncio.PriorityQueue()
        self.running_jobs: Set[str] = set()
        self.recurring_jobs: Dict[str, Job] = {}
        
        self.metrics = JobMetrics()
        self._workers: List[asyncio.Task] = []
        self._scheduler_task: Optional[asyncio.Task] = None
        self._running = False
        self._execution_times: List[float] = []

    async def start(self):
        """Start job scheduler"""
        if self._running:
            logger.warning("Job scheduler already running")
            return
        
        self._running = True
        
        # Start worker tasks
        for i in range(self.max_workers):
            worker = asyncio.create_task(self._worker_loop(i))
            self._workers.append(worker)
        
        # Start scheduler for recurring jobs
        self._scheduler_task = asyncio.create_task(self._scheduler_loop())
        
        logger.info(f"Job scheduler started with {self.max_workers} workers")

    async def stop(self, timeout: float = 30.0):
        """
        Stop job scheduler and wait for completion
        
        Args:
            timeout: Max seconds to wait for graceful shutdown
        """
        if not self._running:
            return
        
        logger.info("Stopping job scheduler")
        self._running = False
        
        # Wait for workers to complete
        tasks = self._workers.copy()
        if self._scheduler_task:
            tasks.append(self._scheduler_task)
        
        if tasks:
            try:
                await asyncio.wait_for(
                    asyncio.gather(*tasks, return_exceptions=True),
                    timeout=timeout,
                )
            except asyncio.TimeoutError:
                logger.warning("Job scheduler shutdown timeout")
                for task in tasks:
                    task.cancel()
        
        logger.info("Job scheduler stopped")

    async def schedule_job(
        self,
        func: Callable,
        args: tuple = (),
        kwargs: Optional[Dict[str, Any]] = None,
        config: Optional[JobConfig] = None,
        delay_seconds: float = 0,
    ) -> Job:
        """
        Schedule a job for execution
        
        Args:
            func: Async function to execute
            args: Function arguments
            kwargs: Function keyword arguments
            config: Job configuration
            delay_seconds: Delay before execution
            
        Returns:
            Scheduled job
        """
        job = Job(
            func=func,
            args=args,
            kwargs=kwargs or {},
            config=config or JobConfig(),
        )
        
        if delay_seconds > 0:
            job.scheduled_at = datetime.utcnow() + timedelta(seconds=delay_seconds)
        else:
            job.scheduled_at = datetime.utcnow()
        
        self.jobs[job.id] = job
        self.metrics.total_jobs_scheduled += 1
        self.metrics.jobs_pending += 1
        
        # Add to priority queue (negative priority for max-heap behavior)
        priority = -job.config.priority.value
        await self.pending_jobs.put((priority, job.scheduled_at, job.id))
        
        logger.debug(f"Scheduled job {job.id} with priority {job.config.priority.name}")
        return job

    async def schedule_recurring_job(
        self,
        func: Callable,
        interval_seconds: float,
        args: tuple = (),
        kwargs: Optional[Dict[str, Any]] = None,
        config: Optional[JobConfig] = None,
    ) -> Job:
        """
        Schedule a recurring job
        
        Args:
            func: Async function to execute
            interval_seconds: Interval between executions
            args: Function arguments
            kwargs: Function keyword arguments
            config: Job configuration
            
        Returns:
            Scheduled recurring job
        """
        job = Job(
            func=func,
            args=args,
            kwargs=kwargs or {},
            config=config or JobConfig(),
            is_recurring=True,
            interval_seconds=interval_seconds,
            next_run_at=datetime.utcnow() + timedelta(seconds=interval_seconds),
        )
        
        self.jobs[job.id] = job
        self.recurring_jobs[job.id] = job
        self.metrics.total_jobs_scheduled += 1
        
        logger.info(
            f"Scheduled recurring job {job.id} with interval {interval_seconds}s"
        )
        return job

    async def cancel_job(self, job_id: str) -> bool:
        """
        Cancel a pending or running job
        
        Args:
            job_id: Job identifier
            
        Returns:
            True if cancelled successfully
        """
        job = self.jobs.get(job_id)
        if not job:
            return False
        
        if job.status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED):
            return False
        
        job.status = JobStatus.CANCELLED
        job.completed_at = datetime.utcnow()
        
        # Remove from recurring jobs
        if job.is_recurring and job_id in self.recurring_jobs:
            del self.recurring_jobs[job_id]
        
        self.metrics.total_jobs_cancelled += 1
        
        logger.info(f"Cancelled job {job_id}")
        return True

    def get_job(self, job_id: str) -> Optional[Job]:
        """Get job by ID"""
        return self.jobs.get(job_id)

    def get_jobs_by_status(self, status: JobStatus) -> List[Job]:
        """Get all jobs with specific status"""
        return [job for job in self.jobs.values() if job.status == status]

    def get_metrics(self) -> JobMetrics:
        """Get current scheduler metrics"""
        self.metrics.jobs_pending = sum(
            1 for job in self.jobs.values() if job.status == JobStatus.PENDING
        )
        self.metrics.jobs_running = len(self.running_jobs)
        self.metrics.active_workers = len(self.running_jobs)
        
        if self._execution_times:
            self.metrics.average_execution_time = (
                sum(self._execution_times) / len(self._execution_times)
            )
        
        return self.metrics

    async def _worker_loop(self, worker_id: int):
        """
        Worker loop to process jobs
        
        Args:
            worker_id: Worker identifier
        """
        logger.debug(f"Worker {worker_id} started")
        
        try:
            while self._running:
                try:
                    # Get job from queue with timeout
                    priority, scheduled_at, job_id = await asyncio.wait_for(
                        self.pending_jobs.get(),
                        timeout=1.0,
                    )
                    
                    # Check if job should run now
                    if scheduled_at > datetime.utcnow():
                        # Put back in queue
                        await self.pending_jobs.put((priority, scheduled_at, job_id))
                        await asyncio.sleep(0.1)
                        continue
                    
                    job = self.jobs.get(job_id)
                    if not job or job.status == JobStatus.CANCELLED:
                        continue
                    
                    # Execute job
                    await self._execute_job(job, worker_id)
                    
                except asyncio.TimeoutError:
                    continue
                except Exception as e:
                    logger.error(f"Error in worker {worker_id}: {e}")
                    
        except asyncio.CancelledError:
            logger.debug(f"Worker {worker_id} cancelled")
        except Exception as e:
            logger.error(f"Fatal error in worker {worker_id}: {e}")

    async def _scheduler_loop(self):
        """Scheduler loop for recurring jobs"""
        try:
            while self._running:
                await asyncio.sleep(1.0)
                
                now = datetime.utcnow()
                
                for job in list(self.recurring_jobs.values()):
                    if job.next_run_at and job.next_run_at <= now:
                        # Schedule next execution
                        priority = -job.config.priority.value
                        await self.pending_jobs.put((priority, now, job.id))
                        
                        # Update next run time
                        job.next_run_at = now + timedelta(seconds=job.interval_seconds)
                        job.status = JobStatus.PENDING
                        
        except asyncio.CancelledError:
            logger.debug("Scheduler loop cancelled")
        except Exception as e:
            logger.error(f"Error in scheduler loop: {e}")

    async def _execute_job(self, job: Job, worker_id: int):
        """
        Execute a job
        
        Args:
            job: Job to execute
            worker_id: Worker identifier
        """
        job.status = JobStatus.RUNNING
        job.started_at = datetime.utcnow()
        self.running_jobs.add(job.id)
        self.metrics.jobs_pending -= 1
        
        logger.debug(f"Worker {worker_id} executing job {job.id}")
        
        try:
            # Execute with timeout if configured
            if job.config.timeout:
                job.result = await asyncio.wait_for(
                    job.func(*job.args, **job.kwargs),
                    timeout=job.config.timeout,
                )
            else:
                job.result = await job.func(*job.args, **job.kwargs)
            
            # Job completed successfully
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.utcnow()
            self.metrics.total_jobs_completed += 1
            
            # Record execution time
            execution_time = (job.completed_at - job.started_at).total_seconds()
            self._execution_times.append(execution_time)
            if len(self._execution_times) > 1000:
                self._execution_times.pop(0)
            
            logger.debug(
                f"Job {job.id} completed in {execution_time:.2f}s by worker {worker_id}"
            )
            
        except asyncio.TimeoutError:
            logger.warning(f"Job {job.id} timed out after {job.config.timeout}s")
            job.last_error = f"Timeout after {job.config.timeout}s"
            await self._handle_job_failure(job)
            
        except Exception as e:
            logger.error(f"Job {job.id} failed: {e}")
            job.last_error = str(e)
            await self._handle_job_failure(job)
            
        finally:
            self.running_jobs.discard(job.id)

    async def _handle_job_failure(self, job: Job):
        """
        Handle job failure with retry logic
        
        Args:
            job: Failed job
        """
        job.retry_count += 1
        
        if job.retry_count <= job.config.max_retries:
            # Retry with exponential backoff
            delay = job.config.retry_delay * (
                job.config.retry_backoff_multiplier ** (job.retry_count - 1)
            )
            
            job.status = JobStatus.RETRYING
            job.scheduled_at = datetime.utcnow() + timedelta(seconds=delay)
            
            logger.info(
                f"Retrying job {job.id} (attempt {job.retry_count}/{job.config.max_retries}) "
                f"after {delay:.1f}s"
            )
            
            # Re-queue job
            priority = -job.config.priority.value
            await self.pending_jobs.put((priority, job.scheduled_at, job.id))
            
        else:
            # Max retries exceeded
            job.status = JobStatus.FAILED
            job.completed_at = datetime.utcnow()
            self.metrics.total_jobs_failed += 1
            
            logger.error(
                f"Job {job.id} failed after {job.retry_count} attempts: {job.last_error}"
            )


# Example usage
if __name__ == "__main__":
    """
    Example background job usage
    """
    
    async def send_notification(user_id: int, message: str):
        """Example job function"""
        print(f"Sending notification to user {user_id}: {message}")
        await asyncio.sleep(0.5)  # Simulate work
        return {"status": "sent", "user_id": user_id}
    
    async def cleanup_task():
        """Example recurring job"""
        print("Running cleanup task")
        await asyncio.sleep(0.1)
    
    async def main():
        # Create scheduler
        scheduler = JobScheduler(max_workers=3)
        await scheduler.start()
        
        # Schedule immediate jobs
        job1 = await scheduler.schedule_job(
            func=send_notification,
            args=(123, "Welcome!"),
            config=JobConfig(priority=JobPriority.HIGH),
        )
        
        # Schedule delayed job
        job2 = await scheduler.schedule_job(
            func=send_notification,
            args=(456, "Reminder"),
            delay_seconds=2,
        )
        
        # Schedule recurring job
        job3 = await scheduler.schedule_recurring_job(
            func=cleanup_task,
            interval_seconds=5,
        )
        
        # Wait for jobs
        await asyncio.sleep(10)
        
        # Get metrics
        metrics = scheduler.get_metrics()
        print(f"Metrics: {metrics}")
        
        # Stop scheduler
        await scheduler.stop()
    
    asyncio.run(main())
