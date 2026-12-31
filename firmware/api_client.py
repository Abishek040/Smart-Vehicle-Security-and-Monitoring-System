"""HTTP/HTTPS REST API client with token auth and retry backoff for Pico 2 W."""

import time
import logger

try:
    import urequests as requests
except ImportError:
    requests = None

try:
    import ujson as json
except ImportError:
    import json


class ApiClient:
    def __init__(self, base_url, device_id, device_token, timeout_s=6):
        self.base_url = base_url.rstrip("/")
        self.device_id = device_id
        self.device_token = device_token
        self.timeout_s = timeout_s

    def _headers(self):
        return {
            "Content-Type": "application/json",
            "X-Device-ID": self.device_id,
            "X-Device-Token": self.device_token,
        }

    def post(self, endpoint, payload, retry=True, max_attempts=2):
        if requests is None:
            return False, {"error": "urequests module unavailable"}

        url = self.base_url + endpoint
        attempts = max_attempts if retry else 1
        for attempt in range(1, attempts + 1):
            resp = None
            try:
                resp = requests.post(
                    url,
                    data=json.dumps(payload),
                    headers=self._headers(),
                    timeout=self.timeout_s,
                )
                status = resp.status_code
                try:
                    body = resp.json()
                except Exception:
                    body = {"raw": resp.text}
                if 200 <= status < 300:
                    return True, body
                logger.warn("API", "POST {} HTTP {}".format(endpoint, status))
                return False, {"status_code": status, "body": body}
            except Exception as exc:
                logger.warn("API", "POST {} attempt {} error: {}".format(endpoint, attempt, exc))
                if attempt < attempts:
                    time.sleep_ms(300 * attempt)
            finally:
                if resp is not None:
                    try:
                        resp.close()
                    except Exception:
                        pass
        return False, {"error": "Backend unreachable"}

    def get(self, endpoint):
        if requests is None:
            return False, {"error": "urequests module unavailable"}

        url = self.base_url + endpoint
        resp = None
        try:
            resp = requests.get(url, headers=self._headers(), timeout=self.timeout_s)
            status = resp.status_code
            body = resp.json()
            if 200 <= status < 300:
                return True, body
            return False, {"status_code": status, "body": body}
        except Exception as exc:
            logger.warn("API", "GET {} error: {}".format(endpoint, exc))
            return False, {"error": str(exc)}
        finally:
            if resp is not None:
                try:
                    resp.close()
                except Exception:
                    pass
