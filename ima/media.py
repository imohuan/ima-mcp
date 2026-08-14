"""File type / size detection for IMA knowledge-base uploads.

Port of the original ``preflight-check.cjs``. Resolution priority:

1. Recognized ``content_type`` wins.
2. Unrecognized ``content_type`` falls back to file extension.
3. No ``content_type`` uses the extension.
4. Neither resolvable -> raises ``ValueError``.
"""

from __future__ import annotations

MB = 1024 * 1024

# extension (no dot) -> (media_type, content_type)
EXT_MAP: dict[str, tuple[int, str]] = {
    "pdf": (1, "application/pdf"),
    "doc": (3, "application/msword"),
    "docx": (3, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    "ppt": (4, "application/vnd.ms-powerpoint"),
    "pptx": (4, "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
    "xls": (5, "application/vnd.ms-excel"),
    "xlsx": (5, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    "csv": (5, "text/csv"),
    "md": (7, "text/markdown"),
    "markdown": (7, "text/markdown"),
    "png": (9, "image/png"),
    "jpg": (9, "image/jpeg"),
    "jpeg": (9, "image/jpeg"),
    "webp": (9, "image/webp"),
    "txt": (13, "text/plain"),
    "xmind": (14, "application/x-xmind"),
    "mp3": (15, "audio/mpeg"),
    "m4a": (15, "audio/x-m4a"),
    "wav": (15, "audio/wav"),
    "aac": (15, "audio/aac"),
}

CONTENT_TYPE_MAP: dict[str, int] = {}
for _media_type, _content_type in EXT_MAP.values():
    CONTENT_TYPE_MAP.setdefault(_content_type, _media_type)
CONTENT_TYPE_MAP.update(
    {
        "text/x-markdown": 7,
        "application/md": 7,
        "application/markdown": 7,
        "application/vnd.xmind.workbook": 14,
        "application/zip": 14,
    }
)

SIZE_LIMITS: dict[int, int] = {
    5: 10 * MB,
    7: 10 * MB,
    13: 10 * MB,
    14: 10 * MB,
    9: 30 * MB,
}
DEFAULT_SIZE_LIMIT = 200 * MB

UNSUPPORTED_VIDEO_EXT = {
    "mp4", "avi", "mov", "mkv", "wmv", "flv", "webm", "m4v", "rmvb", "rm", "3gp",
}
UNSUPPORTED_VIDEO_CT = {
    "video/mp4",
    "video/x-msvideo",
    "video/quicktime",
    "video/x-matroska",
    "video/x-ms-wmv",
    "video/x-flv",
    "video/webm",
}


def _format_size(size: int) -> str:
    if size < MB:
        return f"{size / 1024:.1f} KB"
    return f"{size / MB:.1f} MB"


def detect_media(
    file_name: str,
    content_type: str = "",
    file_size: int | None = None,
) -> dict:
    """Return ``media_type``, ``content_type`` and validated metadata.

    Raises ``ValueError`` when the file type is unsupported or over the size
    limit.
    """
    ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""

    if ext in UNSUPPORTED_VIDEO_EXT:
        raise ValueError(
            f"视频文件（.{ext}）不受支持，仅支持在 ima 桌面端内添加进知识库"
        )
    if content_type in UNSUPPORTED_VIDEO_CT:
        raise ValueError(
            f"视频文件（{content_type}）不受支持，仅支持在 ima 桌面端内添加进知识库"
        )

    media_type: int | None = None
    resolved_ct: str | None = None

    ct_media_type = CONTENT_TYPE_MAP.get(content_type) if content_type else None
    ext_mapping = EXT_MAP.get(ext)

    if ct_media_type is not None:
        media_type, resolved_ct = ct_media_type, content_type
    elif content_type:
        if ext_mapping:
            media_type, resolved_ct = ext_mapping
        else:
            raise ValueError(
                f"无法识别的内容类型 {content_type}"
                f"{' 和文件扩展名 .' + ext if ext else ''}，该文件类型不受支持"
            )
    elif ext_mapping:
        media_type, resolved_ct = ext_mapping
    elif ext:
        raise ValueError(f"无法识别的文件扩展名 .{ext}，该文件类型不受支持")
    else:
        raise ValueError("文件没有扩展名且未提供 content_type，无法判断文件类型")

    assert media_type is not None and resolved_ct is not None

    if file_size is not None:
        limit = SIZE_LIMITS.get(media_type, DEFAULT_SIZE_LIMIT)
        if file_size > limit:
            raise ValueError(
                f"文件大小 {_format_size(file_size)} 超过该类型 {_format_size(limit)} 的上限"
            )

    return {
        "media_type": media_type,
        "content_type": resolved_ct,
        "file_ext": ext,
    }
