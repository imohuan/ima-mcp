"""IMA OpenAPI MCP server.

Wraps the IMA OpenAPI (https://ima.qq.com) into MCP tools for notes and
knowledge-base management.

Credentials are read from the environment variables ``IMA_OPENAPI_CLIENTID``
and ``IMA_OPENAPI_APIKEY`` and only ever sent to the official IMA API.

Entrypoint for Prefect Horizon: ``main.py:mcp``.
"""

from __future__ import annotations

import base64
import time

import httpx
from fastmcp import FastMCP

from ima.client import ima_post
from ima.cos import upload_cos
from ima.media import detect_media

mcp = FastMCP(
    "ima-mcp",
    instructions=(
        "IMA OpenAPI 工具集，管理用户个人笔记（搜索/列表/读取/新建/追加）和知识库"
        "（上传文件、导入网页、搜索、浏览）。所有请求仅发往官方 ima.qq.com。"
    ),
)


def _note_search_body(query: str, search_type: int, sort_type: int, start: int, end: int) -> dict:
    query_info = {"title": query} if search_type == 0 else {"content": query}
    return {
        "search_type": search_type,
        "sort_type": sort_type,
        "query_info": query_info,
        "start": start,
        "end": end,
    }


# ─── Notes ──────────────────────────────────────────────────────────────────


@mcp.tool
def search_notes(
    query: str,
    search_type: int = 0,
    sort_type: int = 0,
    start: int = 0,
    end: int = 20,
) -> dict:
    """搜索笔记。search_type=0 按标题，1 按正文；sort_type=0 更新时间/1 创建时间/2 标题/3 大小。"""
    return ima_post(
        "openapi/note/v1/search_note_book",
        _note_search_body(query, search_type, sort_type, start, end),
    )


@mcp.tool
def list_note_folders(cursor: str = "0", limit: int = 20) -> dict:
    """列出笔记本。首页 cursor 传 \"0\"，后续用 next_cursor。"""
    return ima_post("openapi/note/v1/list_note_folder_by_cursor", {"cursor": cursor, "limit": limit})


@mcp.tool
def list_notes(folder_id: str = "", cursor: str = "", limit: int = 20) -> dict:
    """列出某笔记本内的笔记（folder_id 为空表示全部笔记）。首页 cursor 传空字符串。"""
    body: dict = {"cursor": cursor, "limit": limit}
    if folder_id:
        body["folder_id"] = folder_id
    return ima_post("openapi/note/v1/list_note_by_folder_id", body)


@mcp.tool
def get_note_content(doc_id: str, target_content_format: int = 0) -> dict:
    """读取笔记正文。target_content_format 推荐 0（纯文本），1 为 Markdown。"""
    return ima_post(
        "openapi/note/v1/get_doc_content",
        {"doc_id": doc_id, "target_content_format": target_content_format},
    )


@mcp.tool
def create_note(content: str, content_format: int = 1, folder_id: str = "") -> dict:
    """新建一篇笔记（import_doc）。content_format 固定 1（Markdown），可指定 folder_id。"""
    body: dict = {"content_format": content_format, "content": content}
    if folder_id:
        body["folder_id"] = folder_id
    return ima_post("openapi/note/v1/import_doc", body)


@mcp.tool
def append_note(doc_id: str, content: str, content_format: int = 1) -> dict:
    """追加内容到已有笔记（append_doc）。doc_id 为目标笔记 ID，content_format 固定 1。"""
    return ima_post(
        "openapi/note/v1/append_doc",
        {"doc_id": doc_id, "content_format": content_format, "content": content},
    )


# ─── Knowledge base ─────────────────────────────────────────────────────────


@mcp.tool
def search_knowledge_bases(query: str = "", cursor: str = "", limit: int = 20) -> dict:
    """按名称搜索知识库；query 传空字符串返回用户所有知识库列表。"""
    return ima_post(
        "openapi/wiki/v1/search_knowledge_base",
        {"query": query, "cursor": cursor, "limit": limit},
    )


@mcp.tool
def get_addable_knowledge_bases(cursor: str = "", limit: int = 20) -> dict:
    """列出当前用户有权限添加内容的知识库（添加内容但未指定目标知识库时使用）。"""
    return ima_post(
        "openapi/wiki/v1/get_addable_knowledge_base_list",
        {"cursor": cursor, "limit": limit},
    )


@mcp.tool
def get_knowledge_base(ids: list[str]) -> dict:
    """获取知识库信息（名称、描述、推荐问题等）。ids 为 1-20 个知识库 ID。"""
    return ima_post("openapi/wiki/v1/get_knowledge_base", {"ids": ids})


@mcp.tool
def list_knowledge(
    knowledge_base_id: str,
    cursor: str = "",
    limit: int = 20,
    folder_id: str = "",
) -> dict:
    """浏览知识库内容列表。folder_id 为空表示根目录，limit 范围 1-50。"""
    body: dict = {
        "knowledge_base_id": knowledge_base_id,
        "cursor": cursor,
        "limit": limit,
    }
    if folder_id:
        body["folder_id"] = folder_id
    return ima_post("openapi/wiki/v1/get_knowledge_list", body)


@mcp.tool
def search_knowledge(query: str, knowledge_base_id: str, cursor: str = "") -> dict:
    """在指定知识库内搜索内容（含文件和文件夹）。"""
    return ima_post(
        "openapi/wiki/v1/search_knowledge",
        {"query": query, "knowledge_base_id": knowledge_base_id, "cursor": cursor},
    )


@mcp.tool
def import_urls(
    knowledge_base_id: str,
    urls: list[str],
    folder_id: str = "",
) -> dict:
    """批量导入网页/微信公众号文章到知识库（1-10 个 URL），服务端自动识别类型。"""
    if not 1 <= len(urls) <= 10:
        raise ValueError("urls 数量必须在 1-10 之间")
    body: dict = {
        "knowledge_base_id": knowledge_base_id,
        # import_urls 要求 folder_id 必填，根目录用 knowledge_base_id
        "folder_id": folder_id or knowledge_base_id,
        "urls": urls,
    }
    return ima_post("openapi/wiki/v1/import_urls", body)


@mcp.tool
def add_note_to_knowledge_base(
    knowledge_base_id: str,
    doc_id: str,
    title: str,
    folder_id: str = "",
) -> dict:
    """将已有笔记（doc_id）关联到知识库，无需上传内容（media_type=11）。"""
    body: dict = {
        "media_type": 11,
        "note_info": {"content_id": doc_id},
        "title": title,
        "knowledge_base_id": knowledge_base_id,
    }
    if folder_id:
        body["folder_id"] = folder_id
    return ima_post("openapi/wiki/v1/add_knowledge", body)


@mcp.tool
def check_repeated_names(
    knowledge_base_id: str,
    names: list[dict],
    folder_id: str = "",
) -> dict:
    """检查知识库内是否存在同名文件。names 为 [{name, media_type}] 列表（1-2000 个）。"""
    body: dict = {
        "params": names,
        "knowledge_base_id": knowledge_base_id,
    }
    if folder_id:
        body["folder_id"] = folder_id
    return ima_post("openapi/wiki/v1/check_repeated_names", body)


@mcp.tool
def upload_file_to_knowledge_base(
    file_name: str,
    knowledge_base_id: str,
    content_base64: str = "",
    url: str = "",
    folder_id: str = "",
    content_type: str = "",
    rename_if_duplicate: bool = False,
) -> dict:
    """上传文件到知识库（完整流程：预检 → 重名检查 → create_media → COS → add_knowledge）。

    content_base64 与 url 二选一：base64 为文件二进制内容编码；url 为可下载文件地址
    （服务端下载，适用于 PDF/Word/PPT 等文件型 URL）。
    """
    if bool(content_base64) == bool(url):
        raise ValueError("content_base64 和 url 必须且只能提供其中一个")

    # 1. 取文件字节
    if content_base64:
        try:
            file_bytes = base64.b64decode(content_base64, validate=True)
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"content_base64 解码失败: {exc}") from exc
    else:
        with httpx.Client(follow_redirects=True, timeout=120) as client:
            resp = client.get(url)
            resp.raise_for_status()
            file_bytes = resp.content
            if not content_type:
                content_type = resp.headers.get("content-type", "").split(";")[0].strip()

    # 2. 预检（类型 + 大小）
    meta = detect_media(file_name, content_type, file_size=len(file_bytes))
    media_type = meta["media_type"]
    resolved_ct = meta["content_type"]
    file_ext = meta["file_ext"]

    # 3. 重名检查
    final_name = file_name
    dup_body: dict = {
        "params": [{"name": file_name, "media_type": media_type}],
        "knowledge_base_id": knowledge_base_id,
    }
    if folder_id:
        dup_body["folder_id"] = folder_id
    dup = ima_post("openapi/wiki/v1/check_repeated_names", dup_body)
    results = (dup or {}).get("results", []) if isinstance(dup, dict) else []
    is_repeated = bool(results and results[0].get("is_repeated"))
    if is_repeated and rename_if_duplicate:
        ts = time.strftime("%Y%m%d%H%M%S")
        stem, _, ext = file_name.rpartition(".")
        final_name = f"{stem or file_name}_{ts}.{ext}" if ext else f"{file_name}_{ts}"
    elif is_repeated:
        raise RuntimeError(
            f"知识库中已存在同名文件「{file_name}」。如需保留两者请设置 rename_if_duplicate=true"
        )

    # 4. create_media
    media = ima_post(
        "openapi/wiki/v1/create_media",
        {
            "file_name": final_name,
            "file_size": len(file_bytes),
            "content_type": resolved_ct,
            "knowledge_base_id": knowledge_base_id,
            "file_ext": file_ext,
        },
    )
    media_id = media["media_id"]
    cred = media["cos_credential"]

    # 5. COS 上传
    upload_cos(
        file_bytes,
        secret_id=cred["secret_id"],
        secret_key=cred["secret_key"],
        token=cred["token"],
        bucket=cred["bucket_name"],
        region=cred["region"],
        cos_key=cred["cos_key"],
        content_type=resolved_ct,
        start_time=str(cred["start_time"]),
        expired_time=str(cred["expired_time"]),
    )

    # 6. add_knowledge
    add_body: dict = {
        "media_type": media_type,
        "media_id": media_id,
        "title": final_name,
        "knowledge_base_id": knowledge_base_id,
        "file_info": {
            "cos_key": cred["cos_key"],
            "file_size": len(file_bytes),
            "file_name": final_name,
        },
    }
    if folder_id:
        add_body["folder_id"] = folder_id
    ima_post("openapi/wiki/v1/add_knowledge", add_body)

    return {
        "media_id": media_id,
        "title": final_name,
        "knowledge_base_id": knowledge_base_id,
        "media_type": media_type,
    }


if __name__ == "__main__":
    mcp.run()
