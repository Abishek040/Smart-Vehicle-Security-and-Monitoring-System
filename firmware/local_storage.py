"""Local flash JSONL buffer for critical telemetry/events during Wi-Fi outages.

IMPORTANT: Never caches biometric templates or stale licence grants for unlock
authorization (authentication always fails closed when backend is unreachable).
"""

try:
    import ujson as json
except ImportError:
    import json

import logger


class LocalEventBuffer:
    def __init__(self, filepath="event_buffer.jsonl", max_entries=25):
        self.filepath = filepath
        self.max_entries = max_entries

    def append(self, endpoint, payload):
        entry = {"endpoint": endpoint, "payload": payload}
        try:
            lines = self._read_lines()
            lines.append(json.dumps(entry))
            if len(lines) > self.max_entries:
                lines = lines[-self.max_entries:]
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
                ok, _ = api_client.post(item["endpoint"], item["payload"], retry=False)
                if ok:
                    sent += 1
                else:
                    remaining.append(line)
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
