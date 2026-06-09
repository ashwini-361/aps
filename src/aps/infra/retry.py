"""Tenacity retry wrapper for tool I/O (NFR-4). P2 implements; NOT a counted tool."""
def with_retry(fn):
    raise NotImplementedError("P2: @retry(exponential, max=3) on transient errors")
