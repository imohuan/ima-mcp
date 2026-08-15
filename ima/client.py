"""IMA OpenAPI HTTP client.

All requests go exclusively to the official IMA API (https://ima.qq.com).
Credentials are read from environment variables and only ever sent as HTTP
headers to ima.qq.com. Nothing is logged or persisted.
"""

from __future__ import annotations

import os

import httpx

BASE_URL = "https://ima.qq.com"


def auth_headers() -> dict[str, str]:
    client_id = os.environ.get("IMA_OPENAPI_CLIENTID", "").strip()
    api_key = os.environ.get("IMA_OPENAPI_APIKEY", "").strip()
    if not client_id or not api_key:
        raise RuntimeError(
            "缺少 IMA 凭证：请配置环境变量 IMA_OPENAPI_CLIENTID 和 "
            "IMA_OPENAPI_APIKEY（在 https://ima.qq.com/agent-interface 获取）"
        )
    return {
        "ima-openapi-clientid": client_id,
        "ima-openapi-apikey": api_key,
        "Content-Type": "application/json",
    }


def ima_post(path: str, body: dict) -> dict:
    """POST a JSON body to the IMA API and return the ``data`` field.

    Raises ``RuntimeError`` with the server ``msg`` when ``code`` is non-zero
    (legacy ``retcode``/``errmsg`` fields are also tolerated).
    """
    url = f"{BASE_URL}/{path.lstrip('/')}"
    with httpx.Client(timeout=60) as client:
        resp = client.post(url, json=body, headers=auth_headers())
    try:
        payload = resp.json()
    except ValueError:
        resp.raise_for_status()
        raise RuntimeError(f"IMA API 返回非 JSON 响应 (HTTP {resp.status_code})")
    # 实际响应封装为 {code, msg, data}（旧文档写 retcode/errmsg，做兼容）
    if isinstance(payload, dict):
        code = payload.get("code", payload.get("retcode"))
        if code not in (None, 0):
            msg = payload.get("msg") or payload.get("errmsg") or "未知错误"
            raise RuntimeError(f"IMA API 错误 (code={code}): {msg}")
        return payload.get("data", payload)
    return payload
