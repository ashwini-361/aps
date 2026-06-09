"""Per-source rate limiter (TRD C4). P2 implements; NOT a counted tool."""
class RateLimiter:
    def __init__(self, rpm: int): self.rpm = rpm
    def acquire(self, source: str) -> None:
        raise NotImplementedError("P2: token-bucket per keyed source")
