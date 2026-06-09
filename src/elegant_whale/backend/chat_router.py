from __future__ import annotations

import os
from typing import AsyncGenerator

import httpx
from databricks.sdk import WorkspaceClient
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from .core import Dependencies, create_router
from .core._config import logger

router = create_router()


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]


def _missing_obo_token_error(auth_mode: str) -> HTTPException:
    return HTTPException(
        status_code=401,
        detail=(
            f"auth_mode={auth_mode} requires the X-Forwarded-Access-Token header. "
            "It is set automatically on deployed Databricks Apps for SSO users."
        ),
    )


def _is_databricks_app_runtime() -> bool:
    return bool(os.getenv("DATABRICKS_APP_NAME"))


def _resolve_chat_client(
    auth_mode: str,
    obo_token: str | None,
    app_client: WorkspaceClient,
) -> tuple[WorkspaceClient, str]:
    if auth_mode == "obo":
        if not obo_token:
            raise _missing_obo_token_error(auth_mode)
        return WorkspaceClient(token=obo_token, auth_type="pat"), "obo"

    if auth_mode == "app_sp":
        return app_client, "app_sp"

    if obo_token:
        return WorkspaceClient(token=obo_token, auth_type="pat"), "obo"

    if _is_databricks_app_runtime():
        raise _missing_obo_token_error(auth_mode)

    return app_client, "app_sp"


async def _stream_agent_response(
    host: str,
    auth_headers: dict[str, str],
    messages: list[dict],
    serving_endpoint: str,
) -> AsyncGenerator[str, None]:
    url = f"{host}/serving-endpoints/{serving_endpoint}/invocations"
    headers = {
        **auth_headers,
        "Content-Type": "application/json",
    }
    payload = {
        "input": messages,
        "stream": True,
    }

    async with httpx.AsyncClient(timeout=httpx.Timeout(300.0)) as client:
        async with client.stream(
            "POST",
            url,
            headers=headers,
            json=payload,
        ) as response:
            if response.status_code != 200:
                body = await response.aread()
                yield f'data: {{"error": "{body.decode()}"}}\n\n'
                return
            async for line in response.aiter_lines():
                if line:
                    yield f"{line}\n"


@router.post("/chat", operation_id="chat")
async def chat(
    request: ChatRequest,
    ws: Dependencies.Client,
    headers_dep: Dependencies.Headers,
    config: Dependencies.Config,
):
    obo_token = headers_dep.token.get_secret_value() if headers_dep.token else None
    client, mode_used = _resolve_chat_client(config.auth_mode, obo_token, ws)

    logger.info(f"chat: auth_mode={config.auth_mode} resolved={mode_used}")
    host = client.config.host.rstrip("/")
    auth_headers = client.config.authenticate()

    messages = [{"role": m.role, "content": m.content} for m in request.messages]

    return StreamingResponse(
        _stream_agent_response(host, auth_headers, messages, config.serving_endpoint),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
