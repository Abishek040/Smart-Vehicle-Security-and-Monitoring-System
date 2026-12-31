"""Local flash JSONL buffer for critical telemetry/events during Wi-Fi outages.

IMPORTANT: Never caches biometric templates or stale licence grants for unlock
authorization (authentication always fails closed when backend is unreachable).
"""

try:
    import ujson as json
except ImportError:
    import json

import logger
import random
import time

_BOOT = random.getrandbits(32)


class LocalEventBuffer:
    def __init__(self, filepath="event_buffer.jsonl", max_entries=25):
        self.filepath = filepath
        self.max_entries = max_entries

    def append(self, endpoint, payload):
        entry = {"endpoint": endpoint, "payload": payload, "boot": _BOOT, "ms": time.ticks_ms()}
        try:
            lines = self._read_lines()
            lines.append(json.dumps(entry))
            while len(lines) > self.max_entries:
                # Drop the oldest non-accident entry first.
                for i, line in enumerate(lines):
                    if "accident-event" not in line:
                        del lines[i]
                        break
                else:
                    del lines[0]
            with open(self.filepath, "w") as f:
                for line in lines:
                    f.write(line + "\n")
            logger.info("STORAGE", "Buffered event for {} ({} queued)".format(endpoint, len(lines)))
            return True
        except Exception as exc:
            logger.error("STORAGE", "Buffer write failed: {}".format(exc))
            return False

    def flush(self, api_client, max_batch=5):
        lines = self._read_lines()
        if not lines:
            return 0
        remaining = []
        sent = 0
        for idx, line in enumerate(lines):
            if sent >= max_batch:
                remaining.extend(lines[idx:])
                break
            try:
                item = json.loads(line)
                payload = item["payload"]
                if item.get("boot") == _BOOT:
                    payload["age_seconds"] = time.ticks_diff(time.ticks_ms(), item["ms"]) // 1000
                ok, resp = api_client.post(item["endpoint"], payload, retry=False)
                status = resp.get("status_code") if isinstance(resp, dict) else None
                if ok:
                    sent += 1
                elif status in (400, 404, 409, 422):
                    logger.warn("STORAGE", "Dropping rejected entry (HTTP {})".format(status))
                else:
                    remaining.append(line)
                    if status is None:  # server unreachable: stop, do not stall
                        remaining.extend(lines[idx + 1:])
                        break
            except Exception:
                remaining.append(line)
        try:
            with open(self.filepath, "w") as f:
                for line in remaining:
                    f.write(line + "\n")
        except Exception as exc:
            logger.error("STORAGE", "Buffer rewrite failed: {}".format(exc))
        return sent

    def _read_lines(self):
        try:
            with open(self.filepath, "r") as f:
                return [ln.strip() for ln in f.readlines() if ln.strip()]
        except OSError:
            return []
