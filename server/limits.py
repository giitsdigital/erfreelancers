"""Counts attempts in memory. The app runs as one process."""
import time
from collections import defaultdict, deque
hits = defaultdict(deque)

def allowed(key, limit, seconds):
    now = time.monotonic()
    if len(hits) > 5000: hits.clear()
    q = hits[key]
    while q and now - q[0] > seconds: q.popleft()
    if len(q) >= limit: return False
    q.append(now); return True
