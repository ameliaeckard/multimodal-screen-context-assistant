# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Classifies processing errors for user-facing recovery messages. It avoids exposing sensitive details.
# -------------------------
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import math


@dataclass(frozen=True)
class Recovery:
    message: str
    retry: bool
    delay: float = 0.0


def classify_failure(exc, failures=1, *, max_failures=5):
    name = type(exc).__name__
    status = getattr(exc, "status_code", None)
    if isinstance(exc, PermissionError):
        return Recovery("Capture permission withdrawn.", False)
    if status in (401, 403) or name in ("AuthenticationError", "PermissionDeniedError"):
        return Recovery("API authentication or access failed. Check the key and account permissions before restarting.", False)
    if status in (400, 404, 422) or name in ("BadRequestError", "NotFoundError", "UnprocessableEntityError"):
        return Recovery("API rejected this configuration or model. Check model access and compatibility, then restart.", False)
    transient = (status in (408, 409, 429) or isinstance(status, int) and status >= 500
                 or name in ("APIConnectionError", "APITimeoutError", "RateLimitError", "TimeoutError", "ConnectionError"))
    if not transient:
        return Recovery("Operation failed (" + name + "). Check the input or configuration.", False)
    if failures >= max_failures:
        return Recovery("Monitoring stopped after repeated temporary API failures. Check network, quota or service availability.", False)
    delay = min(60.0, 2.0 ** max(1, failures))
    headers = getattr(getattr(exc, "response", None), "headers", {}) or {}
    retry = headers.get("retry-after")
    if retry:
        try:
            server = float(retry)
        except (ValueError, TypeError):
            try:
                server = (parsedate_to_datetime(retry) - datetime.now(timezone.utc)).total_seconds()
            except (ValueError, TypeError, OverflowError):
                server = 0.0
        if math.isfinite(server):
            if server > 120:
                return Recovery("API requested a long retry delay. Monitoring stopped; restart after the service recovers.", False)
            delay = max(delay, server)
    return Recovery("Temporary API failure; monitoring will retry in " + str(round(delay)) + "s.", True, delay)
