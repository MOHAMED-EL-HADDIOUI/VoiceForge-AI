"""
Batch Processing Queue System

Provides efficient batch processing with configurable batch sizes,
timeouts, error handling, and retry logic.

Features:
- Automatic batching with size and time triggers
- Concurrent batch processing
- Error handling and retry logic
- Dead letter queue for failed items
- Metrics and monitoring
- Graceful shutdown

Usage:
    from Backend.shared.batch_processing import BatchProcessor, BatchConfig

    # Define processor function
    async def process_batch(items: List[Dict]) -> List[bool]:
        results = []
        for item in items:
            # Process item
            success = await process_item(item)
            results.append(success)
        return results

    # Create processor
    processor = BatchProcessor(
        process_func=process_batch,
        config=BatchConfig(
            batch_size=100,
            batch_timeout=5.0,
        )
    )

    # Start processing
    await processor.start()

    # Add items
    await processor.add_item({"id": 1, "data": "..."})

    # Stop processing
    await processor.stop()
"""

import asyncio
import logging
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Deque, Dict, Generic, List, Optional, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


class BatchStatus(str, Enum):
    """Batch processing status"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"


@dataclass
class BatchConfig:
    """Batch processing configuration"""
    batch_size: int = 100  # Max items per batch
    batch_timeout: float = 5.0  # Max seconds to wait for batch to fill
    max_concurrent_batches: int = 5  # Max batches processing concurrently
    max_retries: int = 3  # Max retry attempts for failed items
    retry_delay: float = 1.0  # Delay between retries (seconds)
    retry_backoff_multiplier: float = 2.0  # Exponential backoff multiplier
    enable_dead_letter_queue: bool = True  # Enable DLQ for failed items
    max_queue_size: int = 10000  # Max items in queue


@dataclass
class BatchItem(Generic[T]):
    """Wrapper for batch items with metadata"""
    data: T
    added_at: datetime = field(default_factory=datetime.utcnow)
    retry_count: int = 0
    last_error: Optional[str] = None


@dataclass
class BatchMetrics:
    """Batch processing metrics"""
    total_items_processed: int = 0
    total_items_failed: int = 0
    total_batches_processed: int = 0
    total_batches_failed: int = 0
    items_in_queue: int = 0
    items_in_dlq: int = 0
    current_batch_size: int = 0
    average_batch_size: float = 0.0
    average_processing_time: float = 0.0


class BatchProcessor(Generic[T]):
    """
    Batch processor with automatic batching and retry logic
    
    Collects items into batches and processes them efficiently
    with configurable batch sizes, timeouts, and error handling.
    """

    def __init__(
        self,
        process_func: Callable[[List[T]], Any],
        config: Optional[BatchConfig] = None,
        name: str = "batch_processor",
    ):
        """
        Initialize batch processor
        
        Args:
            process_func: Async function to process batches
                         Should accept List[T] and return List[bool] or None
            config: Batch processing configuration
            name: Processor name for logging
        """
        self.process_func = process_func
        self.config = config or BatchConfig()
        self.name = name
        
        self.queue: Deque[BatchItem[T]] = deque()
        self.dead_letter_queue: Deque[BatchItem[T]] = deque()
        
        self.metrics = BatchMetrics()
        self._processing_task: Optional[asyncio.Task] = None
        self._batch_timer_task: Optional[asyncio.Task] = None
        self._running = False
        self._batch_ready = asyncio.Event()
        self._processing_times: Deque[float] = deque(maxlen=100)
        self._batch_sizes: Deque[int] = deque(maxlen=100)

    async def start(self):
        """Start batch processing"""
        if self._running:
            logger.warning(f"Batch processor {self.name} already running")
            return
        
        self._running = True
        self._processing_task = asyncio.create_task(self._processing_loop())
        self._batch_timer_task = asyncio.create_task(self._batch_timer_loop())
        
        logger.info(f"Batch processor {self.name} started")

    async def stop(self, timeout: float = 30.0):
        """
        Stop batch processing and wait for completion
        
        Args:
            timeout: Max seconds to wait for graceful shutdown
        """
        if not self._running:
            return
        
        logger.info(f"Stopping batch processor {self.name}")
        self._running = False
        
        # Signal batch ready to process remaining items
        self._batch_ready.set()
        
        # Wait for tasks to complete
        tasks = []
        if self._processing_task:
            tasks.append(self._processing_task)
        if self._batch_timer_task:
            tasks.append(self._batch_timer_task)
        
        if tasks:
            try:
                await asyncio.wait_for(
                    asyncio.gather(*tasks, return_exceptions=True),
                    timeout=timeout,
                )
            except asyncio.TimeoutError:
                logger.warning(f"Batch processor {self.name} shutdown timeout")
                for task in tasks:
                    task.cancel()
        
        logger.info(f"Batch processor {self.name} stopped")

    async def add_item(self, item: T) -> bool:
        """
        Add item to processing queue
        
        Args:
            item: Item to process
            
        Returns:
            True if added successfully, False if queue full
        """
        if len(self.queue) >= self.config.max_queue_size:
            logger.warning(f"Queue full for {self.name}, dropping item")
            return False
        
        batch_item = BatchItem(data=item)
        self.queue.append(batch_item)
        self.metrics.items_in_queue = len(self.queue)
        
        # Check if batch is ready
        if len(self.queue) >= self.config.batch_size:
            self._batch_ready.set()
        
        return True

    async def add_items(self, items: List[T]) -> int:
        """
        Add multiple items to queue
        
        Args:
            items: Items to add
            
        Returns:
            Number of items successfully added
        """
        added = 0
        for item in items:
            if await self.add_item(item):
                added += 1
            else:
                break
        return added

    def get_metrics(self) -> BatchMetrics:
        """Get current processing metrics"""
        self.metrics.items_in_queue = len(self.queue)
        self.metrics.items_in_dlq = len(self.dead_letter_queue)
        
        if self._batch_sizes:
            self.metrics.average_batch_size = sum(self._batch_sizes) / len(self._batch_sizes)
        
        if self._processing_times:
            self.metrics.average_processing_time = sum(self._processing_times) / len(self._processing_times)
        
        return self.metrics

    async def _processing_loop(self):
        """Main processing loop"""
        try:
            while self._running or len(self.queue) > 0:
                # Wait for batch to be ready
                await self._batch_ready.wait()
                self._batch_ready.clear()
                
                # Process batches while queue has items
                while len(self.queue) > 0:
                    batch = self._get_batch()
                    if not batch:
                        break
                    
                    await self._process_batch(batch)
                    
        except asyncio.CancelledError:
            logger.debug(f"Processing loop cancelled for {self.name}")
        except Exception as e:
            logger.error(f"Error in processing loop for {self.name}: {e}")

    async def _batch_timer_loop(self):
        """Timer loop to trigger batch processing on timeout"""
        try:
            while self._running:
                await asyncio.sleep(self.config.batch_timeout)
                
                # Trigger batch processing if queue has items
                if len(self.queue) > 0:
                    self._batch_ready.set()
                    
        except asyncio.CancelledError:
            logger.debug(f"Batch timer loop cancelled for {self.name}")
        except Exception as e:
            logger.error(f"Error in batch timer loop for {self.name}: {e}")

    def _get_batch(self) -> List[BatchItem[T]]:
        """Extract a batch from the queue"""
        batch = []
        batch_size = min(self.config.batch_size, len(self.queue))
        
        for _ in range(batch_size):
            if self.queue:
                batch.append(self.queue.popleft())
        
        self.metrics.current_batch_size = len(batch)
        self._batch_sizes.append(len(batch))
        
        return batch

    async def _process_batch(self, batch: List[BatchItem[T]]):
        """
        Process a batch of items
        
        Args:
            batch: Batch items to process
        """
        if not batch:
            return
        
        start_time = datetime.utcnow()
        
        try:
            # Extract data from batch items
            items = [item.data for item in batch]
            
            # Process batch
            logger.debug(f"Processing batch of {len(items)} items for {self.name}")
            results = await self.process_func(items)
            
            # Handle results
            if results is None:
                # Assume all succeeded if no results returned
                results = [True] * len(items)
            
            # Process results
            for batch_item, success in zip(batch, results):
                if success:
                    self.metrics.total_items_processed += 1
                else:
                    await self._handle_failed_item(batch_item)
            
            self.metrics.total_batches_processed += 1
            
            # Record processing time
            processing_time = (datetime.utcnow() - start_time).total_seconds()
            self._processing_times.append(processing_time)
            
            logger.debug(
                f"Batch processed for {self.name}: "
                f"{len(items)} items in {processing_time:.2f}s"
            )
            
        except Exception as e:
            logger.error(f"Error processing batch for {self.name}: {e}")
            self.metrics.total_batches_failed += 1
            
            # Handle all items as failed
            for batch_item in batch:
                batch_item.last_error = str(e)
                await self._handle_failed_item(batch_item)

    async def _handle_failed_item(self, item: BatchItem[T]):
        """
        Handle failed item with retry logic
        
        Args:
            item: Failed batch item
        """
        item.retry_count += 1
        
        if item.retry_count <= self.config.max_retries:
            # Retry with exponential backoff
            delay = self.config.retry_delay * (
                self.config.retry_backoff_multiplier ** (item.retry_count - 1)
            )
            
            logger.debug(
                f"Retrying item (attempt {item.retry_count}/{self.config.max_retries}) "
                f"after {delay:.1f}s for {self.name}"
            )
            
            await asyncio.sleep(delay)
            self.queue.append(item)
            
        else:
            # Max retries exceeded
            logger.warning(
                f"Item failed after {item.retry_count} attempts for {self.name}, "
                f"moving to DLQ"
            )
            
            self.metrics.total_items_failed += 1
            
            if self.config.enable_dead_letter_queue:
                self.dead_letter_queue.append(item)
                self.metrics.items_in_dlq = len(self.dead_letter_queue)

    def get_dead_letter_items(self, limit: Optional[int] = None) -> List[T]:
        """
        Get items from dead letter queue
        
        Args:
            limit: Max items to return
            
        Returns:
            List of failed items
        """
        items = list(self.dead_letter_queue)
        if limit:
            items = items[:limit]
        return [item.data for item in items]

    def clear_dead_letter_queue(self):
        """Clear all items from dead letter queue"""
        count = len(self.dead_letter_queue)
        self.dead_letter_queue.clear()
        self.metrics.items_in_dlq = 0
        logger.info(f"Cleared {count} items from DLQ for {self.name}")


# Example usage
if __name__ == "__main__":
    """
    Example batch processing usage
    """
    
    async def process_user_events(events: List[Dict]) -> List[bool]:
        """Example batch processor function"""
        results = []
        for event in events:
            try:
                # Simulate processing
                await asyncio.sleep(0.01)
                print(f"Processed event: {event['id']}")
                results.append(True)
            except Exception as e:
                print(f"Failed to process event: {e}")
                results.append(False)
        return results
    
    async def main():
        # Create processor
        processor = BatchProcessor(
            process_func=process_user_events,
            config=BatchConfig(
                batch_size=10,
                batch_timeout=2.0,
                max_retries=2,
            ),
            name="user_events",
        )
        
        # Start processing
        await processor.start()
        
        # Add items
        for i in range(25):
            await processor.add_item({"id": i, "type": "click"})
            await asyncio.sleep(0.1)
        
        # Wait for processing
        await asyncio.sleep(5)
        
        # Get metrics
        metrics = processor.get_metrics()
        print(f"Metrics: {metrics}")
        
        # Stop processor
        await processor.stop()
    
    asyncio.run(main())
