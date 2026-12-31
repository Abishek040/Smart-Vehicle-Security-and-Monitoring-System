"""Optional Firebase Realtime Database cloud sync adapter.

Keeps all Firebase service-account credentials strictly on the backend server.
When FIREBASE_ENABLED=0 (default local development mode), every call is a safe
no-op so the project runs cleanly using SQLite alone.
"""

from __future__ import annotations
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class FirebaseCloudService:
    """Thin wrapper around Firebase Admin SDK Realtime Database."""

    def __init__(
        self,
        enabled: bool = False,
        database_url: str = "",
        service_account_path: str = "cloud/firebase_config.json",
        root_path: str = "smart_vehicle_system",
    ) -> None:
        self.enabled = enabled
        self.database_url = database_url
        self.service_account_path = Path(service_account_path)
        self.root_path = root_path.strip("/") or "smart_vehicle_system"
        self._ready = False
        self._db_mod = None

        if self.enabled:
            self._initialise()

    def _initialise(self) -> None:
        if not self.database_url:
            logger.warning("FIREBASE_ENABLED=1 but FIREBASE_DATABASE_URL is empty; running local-only.")
            return
        if not self.service_account_path.exists():
            logger.warning(
                "Firebase service account file not found at %s; running local-only.",
                self.service_account_path,
            )
            return

        try:
            import firebase_admin
            from firebase_admin import credentials, db as fb_db

            if not firebase_admin._apps:
                cred = credentials.Certificate(str(self.service_account_path))
                firebase_admin.initialize_app(cred, {"databaseURL": self.database_url})
            self._db_mod = fb_db
            self._ready = True
            logger.info("Firebase Realtime Database sync initialised (%s).", self.database_url)
        except Exception as exc:
            logger.warning("Could not initialise Firebase Admin SDK: %s", exc)
            self._ready = False

    @property
    def is_ready(self) -> bool:
        return self._ready

    def write_node(self, subpath: str, payload: dict[str, Any]) -> bool:
        if not self._ready or self._db_mod is None:
            return False
        try:
            ref = self._db_mod.reference(f"{self.root_path}/{subpath.lstrip('/')}")
            ref.set(payload)
            return True
        except Exception as exc:
            logger.error("Firebase write failed for %s: %s", subpath, exc)
            return False

    def sync_vehicle_status(self, vehicle_dict: dict[str, Any]) -> bool:
        vid = vehicle_dict.get("vehicle_id")
        if not vid:
            return False
        return self.write_node(f"vehicles/{vid}/status", vehicle_dict)

    def sync_location(self, location_dict: dict[str, Any]) -> bool:
        vid = location_dict.get("vehicle_id")
        lid = location_dict.get("location_id")
        if not vid or not lid:
            return False
        return self.write_node(f"locations/{vid}/{lid}", location_dict)

    def sync_event(self, event_dict: dict[str, Any]) -> bool:
        eid = event_dict.get("event_id")
        if not eid:
            return False
        return self.write_node(f"accident_events/{eid}", event_dict)
