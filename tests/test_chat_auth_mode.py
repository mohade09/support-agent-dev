import os
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

version_module = types.ModuleType("elegant_whale._version")
version_module.version = "0.0.0-test"
sys.modules["elegant_whale._version"] = version_module

metadata_module = types.ModuleType("elegant_whale._metadata")
metadata_module.app_name = "elegant-whale"
metadata_module.app_slug = "elegant_whale"
metadata_module.api_prefix = "/api"
metadata_module.dist_dir = ROOT / "missing-test-dist"
sys.modules["elegant_whale._metadata"] = metadata_module

from fastapi import HTTPException

from elegant_whale.backend.chat_router import ChatRequest, chat
from elegant_whale.backend.core._config import AppConfig
from elegant_whale.backend.core._headers import DatabricksAppsHeaders


class DummyWorkspaceConfig:
    host = "https://example.databricks.com"

    def authenticate(self) -> dict[str, str]:
        return {"Authorization": "Bearer app-sp-token"}


class ChatAuthModeTests(unittest.IsolatedAsyncioTestCase):
    async def test_default_auth_mode_rejects_missing_forwarded_token(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ELEGANT_WHALE_AUTH_MODE", None)
            config = AppConfig()

        with self.assertRaises(HTTPException) as raised:
            await chat(
                ChatRequest(messages=[]),
                SimpleNamespace(config=DummyWorkspaceConfig()),
                DatabricksAppsHeaders(
                    host=None,
                    user_name=None,
                    user_id=None,
                    user_email=None,
                    request_id=None,
                    token=None,
                ),
                config,
            )

        self.assertEqual(raised.exception.status_code, 401)


def _manifest_auth_mode(path: Path) -> str:
    lines = path.read_text().splitlines()
    for index, line in enumerate(lines):
        if line.strip() == "- name: ELEGANT_WHALE_AUTH_MODE":
            for value_line in lines[index + 1 : index + 4]:
                stripped = value_line.strip()
                if stripped.startswith("value:"):
                    return stripped.split(":", 1)[1].strip().strip('"')
    raise AssertionError(f"ELEGANT_WHALE_AUTH_MODE value not found in {path}")


class DeployManifestAuthModeTests(unittest.TestCase):
    def test_deploy_manifests_default_to_strict_obo(self):
        for relative_path in ("app.yml", ".build/app.yml"):
            with self.subTest(relative_path=relative_path):
                self.assertEqual("obo", _manifest_auth_mode(ROOT / relative_path))
