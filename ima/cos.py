"""Tencent COS signed PUT upload (port of ``cos-upload.cjs``).

Implements the COS V5 object upload signature (HMAC-SHA1) so we can upload a
file to COS using the temporary credentials returned by ``create_media``.
"""

from __future__ import annotations

import hashlib
import hmac

import httpx


def _hmac_sha1(key: bytes, data: str) -> str:
    return hmac.new(key, data.encode("utf-8"), hashlib.sha1).hexdigest()


def _sha1(data: str) -> str:
    return hashlib.sha1(data.encode("utf-8")).hexdigest()


def _build_authorization(
    secret_id: str,
    secret_key: str,
    method: str,
    pathname: str,
    hostname: str,
    content_length: int,
    start_time: str,
    expired_time: str,
) -> str:
    key_time = f"{start_time};{expired_time}"
    sign_key = _hmac_sha1(secret_key.encode("utf-8"), key_time)

    # Sign host + content-length (sorted, lowercased), matching cos-upload.cjs
    http_headers = f"content-length={content_length}&host={hostname}"
    http_string = f"{method.lower()}\n{pathname}\n\n{http_headers}\n"

    string_to_sign = f"sha1\n{key_time}\n{_sha1(http_string)}\n"
    signature = _hmac_sha1(sign_key.encode("utf-8"), string_to_sign)

    return (
        "q-sign-algorithm=sha1"
        f"&q-ak={secret_id}"
        f"&q-sign-time={key_time}"
        f"&q-key-time={key_time}"
        "&q-header-list=content-length;host"
        "&q-url-param-list="
        f"&q-signature={signature}"
    )


def upload_cos(
    file_bytes: bytes,
    *,
    secret_id: str,
    secret_key: str,
    token: str,
    bucket: str,
    region: str,
    cos_key: str,
    content_type: str,
    start_time: str,
    expired_time: str,
) -> None:
    """Upload ``file_bytes`` to COS via a signed PUT request.

    Raises ``RuntimeError`` when the upload does not return a 2xx status.
    """
    hostname = f"{bucket}.cos.{region}.myqcloud.com"
    pathname = f"/{cos_key}"
    url = f"https://{hostname}{pathname}"

    authorization = _build_authorization(
        secret_id=secret_id,
        secret_key=secret_key,
        method="PUT",
        pathname=pathname,
        hostname=hostname,
        content_length=len(file_bytes),
        start_time=start_time,
        expired_time=expired_time,
    )

    headers = {
        "Content-Type": content_type,
        "Content-Length": str(len(file_bytes)),
        "Authorization": authorization,
        "x-cos-security-token": token,
    }

    with httpx.Client(timeout=300) as client:
        resp = client.put(url, content=file_bytes, headers=headers)
    if not (200 <= resp.status_code < 300):
        raise RuntimeError(f"COS 上传失败 (HTTP {resp.status_code}): {resp.text[:500]}")
