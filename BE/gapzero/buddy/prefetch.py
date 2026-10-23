"""Background enrichment: look up public CVE facts the feed has not seen yet.

A failure that mentions a CVE gets its public severity and KEV status without
anyone asking, so the next poll can re-rank it. The same outbound guard and
cache apply; lookups run one at a time and are capped per day.
"""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from typing import Iterable

from . import research

LOG = logging.getLogger("gapzero.buddy")
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="buddy-prefetch")
_inflight: set[str] = set()
_lock = Lock()
PER_FEED = 3


def schedule(cve_ids: Iterable[str], researcher, settings, *, inline: bool = False) -> list[str]:
    """Queue up to three uncached CVE lookups; returns the ones queued."""
    queued: list[str] = []
    with _lock:
        for cve_id in cve_ids:
            if len(queued) >= PER_FEED:
                break
            if cve_id in _inflight or research.recently_missed(cve_id):
                continue
            if research.cooling_down():
                break
            _inflight.add(cve_id)
            queued.append(cve_id)
    for cve_id in queued:
        if inline:
            _run(cve_id, researcher, settings)
        else:
            _executor.submit(_run, cve_id, researcher, settings)
    return queued


def _run(cve_id: str, researcher, settings) -> None:
    try:
        researcher.research(None, cve_id, settings)
    except Exception as error:  # enrichment is best effort; the feed keeps working
        LOG.warning("buddy prefetch failed (%s)", type(error).__name__)
    finally:
        with _lock:
            _inflight.discard(cve_id)
