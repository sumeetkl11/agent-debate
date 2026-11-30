I'll create a production-ready, thread-safe Token Bucket Rate Limiter in Python with comprehensive implementation and examples.

```python
"""
Token Bucket Rate Limiter Implementation

A thread-safe token bucket algorithm for rate limiting with the following characteristics:
- Tokens are added to the bucket at a constant rate (refill_rate)
- Bucket has a maximum capacity
- Each request consumes one or more tokens
- Requests are allowed if sufficient tokens are available
- Thread-safe for concurrent access
"""

import threading
import time
from typing import Optional

class TokenBucket:
    """
    Thread-safe token bucket rate limiter.
    
    The bucket starts full and refills at a constant rate. Tokens are consumed
    on each request. If insufficient tokens are available, the request is denied.
    
    Args:
        capacity: Maximum number of tokens the bucket can hold
        refill_rate: Number of tokens added per second
        
    Example:
        # Allow 10 requests per second with burst capacity of 10
        limiter = TokenBucket(capacity=10, refill_rate=10)
        
        if limiter.consume(1):
            # Process request
            pass
        else:
            # Rate limit exceeded
            pass
    """
    
    def __init__(self, capacity: float, refill_rate: float):
        """
        Initialize the token bucket.
        
        Args:
            capacity: Maximum tokens the bucket can hold (must be positive)
            refill_rate: Tokens added per second (must be positive)
            
        Raises:
            ValueError: If capacity or refill_rate is not positive
        """
        if capacity <= 0:
            raise ValueError("Capacity must be positive")
        if refill_rate <= 0:
            raise ValueError("Refill rate must be positive")
            
        self._capacity = float(capacity)
        self._refill_rate = float(refill_rate)
        self._tokens = float(capacity)  # Start with a full bucket
        self._last_refill_time = time.monotonic()
        self._lock = threading.Lock()
    
    def _refill(self) -> None:
        """
        Refill tokens based on elapsed time since last refill.
        Must be called while holding the lock.
        """
        now = time.monotonic()
        elapsed = now - self._last_refill_time
        
        # Calculate tokens to add based on elapsed time
        tokens_to_add = elapsed * self._refill_rate
        
        # Update tokens, capping at capacity
        self._tokens = min(self._capacity, self._tokens + tokens_to_add)
        self._last_refill_time = now
    
    def consume(self, tokens: float = 1) -> bool:
        """
        Attempt to consume tokens from the bucket.
        
        Args:
            tokens: Number of tokens to consume (default: 1)
            
        Returns:
            True if tokens were consumed successfully, False if insufficient tokens
            
        Raises:
            ValueError: If tokens is not positive
        """
        if tokens <= 0:
            raise ValueError("Token count must be positive")
            
        with self._lock:
            self._refill()
            
            if self._tokens >= tokens:
                self._tokens -= tokens
                return True
            return False
    
    def try_consume(self, tokens: float = 1, wait_time: Optional[float] = None) -> bool:
        """
        Attempt to consume tokens, optionally waiting if insufficient tokens available.
        
        Args:
            tokens: Number of tokens to consume
            wait_time: Maximum time to wait in seconds (None for no waiting)
            
        Returns:
            True if tokens were consumed, False if timed out or insufficient tokens
        """
        if tokens <= 0:
            raise ValueError("Token count must be positive")
            
        if wait_time is None:
            return self.consume(tokens)
        
        deadline = time.monotonic() + wait_time
        
        while True:
            if self.consume(tokens):
                return True
            
            # Calculate time until tokens would be available
            with self._lock:
                tokens_needed = tokens - self._tokens
                time_to_wait = tokens_needed / self._refill_rate
            
            # Check if we have time to wait
            now = time.monotonic()
            remaining_time = deadline - now
            
            if remaining_time <= 0:
                return False
            
            # Sleep for the minimum of time needed and remaining time
            sleep_time = min(time_to_wait, remaining_time)
            time.sleep(sleep_time)
    
    def get_available_tokens(self) -> float:
        """
        Get the current number of available tokens.
        
        Returns:
            Current token count
        """
        with self._lock:
            self._refill()
            return self._tokens
    
    def reset(self) -> None:
        """Reset the bucket to full capacity."""
        with self._lock:
            self._tokens = self._capacity
            self._last_refill_time = time.monotonic()
    
    @property
    def capacity(self) -> float:
        """Get the bucket capacity."""
        return self._capacity
    
    @property
    def refill_rate(self) -> float:
        """Get the refill rate (tokens per second)."""
        return self._refill_rate

if __name__ == "__main__":
    # Usage Example
    print("=== Token Bucket Rate Limiter Demo ===\n")
    
    # Create a rate limiter: 5 requests per second, burst capacity of 10
    limiter = TokenBucket(capacity=10, refill_rate=5)
    
    print("Configuration:")
    print(f"  Capacity: {limiter.capacity} tokens")
    print(f"  Refill Rate: {limiter.refill_rate} tokens/second")
    print(f"  Initial tokens: {limiter.get_available_tokens():.2f}\n")
    
    # Simulate burst of requests
    print("Simulating burst of 15 requests:")
    allowed = 0
    denied = 0
    
    for i in range(15):
        if limiter.consume(1):
            allowed += 1
            print(f"  Request {i+1}: ALLOWED (tokens: {limiter.get_available_tokens():.2f})")
        else:
            denied += 1
            print(f"  Request {i+1}: DENIED (tokens: {limiter.get_available_tokens():.2f})")
    
    print(f"\nResults: {allowed} allowed, {denied} denied\n")
    
    # Demonstrate refill
    print("Waiting 2 seconds for token refill...")
    time.sleep(2)
    print(f"Tokens after refill: {limiter.get_available_tokens():.2f}\n")
    
    # Demonstrate try_consume with wait
    print("Testing try_consume with 1 second wait:")
    start = time.time()
    if limiter.try_consume(5, wait_time=1.0):
        elapsed = time.time() - start
        print(f"  Request succeeded after {elapsed:.2f}s")
        print(f"  Remaining tokens: {limiter.get_available_tokens():.2f}\n")
    
    # Thread safety demonstration
    print("=== Thread Safety Demo ===\n")
    
    limiter.reset()
    request_count = {"allowed": 0, "denied": 0}
    lock = threading.Lock()
    
    def make_requests(thread_id: int, count: int):
        """Simulate multiple requests from a thread."""
        for i in range(count):
            if limiter.consume(1):
                with lock:
                    request_count["allowed"] += 1
            else:
                with lock:
                    request_count["denied"] += 1
            time.sleep(0.01)  # Small delay between requests
    
    # Create multiple threads
    threads = []
    for i in range(5):
        thread = threading.Thread(target=make_requests, args=(i, 10))
        threads.append(thread)
        thread.start()
    
    # Wait for all threads
    for thread in threads:
        thread.join()
    
    print(f"50 requests from 5 threads:")
    print(f"  Allowed: {request_count['allowed']}")
    print(f"  Denied: {request_count['denied']}")
    print(f"  Final tokens: {limiter.get_available_tokens():.2f}")
```

This implementation provides:

**Core Features:**
- Thread-safe token bucket using `threading.Lock`
- Automatic token refill based on elapsed time
- Configurable capacity and refill rate
- Uses `time.monotonic()` for accurate time measurements immune to system clock changes

**Key Methods:**
- `consume(tokens)`: Try to consume tokens, returns True/False
- `try_consume(tokens, wait_time)`: Optionally wait for tokens to become available
- `get_available_tokens()`: Check current token count
- `reset()`: Reset bucket to full capacity

**Thread Safety:**
- All shared state protected by lock
- Refill calculation happens atomically with token consumption
- Safe for concurrent access from multiple threads

**Production Considerations:**
- Input validation with clear error messages
- Comprehensive docstrings
- Type hints for better IDE support
- Monotonic clock prevents time-based attacks
- Efficient implementation with minimal overhead

The example demonstrates burst handling, token refill, waiting behavior, and thread safety with concurrent requests.