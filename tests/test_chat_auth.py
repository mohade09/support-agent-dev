import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

metadata = types.ModuleType("elegant_whale._metadata")
metadata.api_prefix = "/api"
metadata.app_name = "test-app"
metadata.app_slug = "elegant_whale"
metadata.dist_dir = Path("/nonexistent")
sys.modules.setdefault("elegant_whale._metadata", metadata)

from elegant_whale.backend.chat_router import _resolve_chat_client


class ChatAuthResolutionTests(unittest.TestCase):
    def test_auto_without_token_fails_closed_in_databricks_app(self) -> None:
        with patch.dict(os.environ, {"DATABRICKS_APP_NAME": "support-agent-ui"}):
            with self.assertRaises(HTTPException) as raised:
                _resolve_chat_client("auto", None, object())  # type: ignore[arg-type]

        self.assertEqual(raised.exception.status_code, 401)
        self.assertIn("X-Forwarded-Access-Token", raised.exception.detail)

    def test_auto_without_token_keeps_local_app_sp_fallback(self) -> None:
        app_client = object()

        with patch.dict(os.environ, {}, clear=True):
            client, mode = _resolve_chat_client(
                "auto",
                None,
                app_client,  # type: ignore[arg-type]
            )

        self.assertIs(client, app_client)
        self.assertEqual(mode, "app_sp")

    def test_strict_obo_without_token_still_rejects(self) -> None:
        with self.assertRaises(HTTPException) as raised:
            _resolve_chat_client("obo", None, object())  # type: ignore[arg-type]

        self.assertEqual(raised.exception.status_code, 401)

    def test_app_sp_mode_ignores_missing_token(self) -> None:
        app_client = object()

        with patch.dict(os.environ, {"DATABRICKS_APP_NAME": "support-agent-ui"}):
            client, mode = _resolve_chat_client(
                "app_sp",
                None,
                app_client,  # type: ignore[arg-type]
            )

        self.assertIs(client, app_client)
        self.assertEqual(mode, "app_sp")


if __name__ == "__main__":
    unittest.main()
