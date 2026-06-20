from __future__ import annotations

import hashlib
import re
from pathlib import Path


GREEK_RE = re.compile(r"[\u0370-\u03ff]")


def sha1_text(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def document_id_for_filename(filename: str) -> str:
    return sha1_text(Path(filename).name)[:12]


def stable_id(*parts: object, length: int = 16) -> str:
    return sha1_text("::".join(str(p) for p in parts))[:length]


def estimate_tokens(text: str) -> int:
    try:
        import tiktoken

        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text))
    except Exception:
        return max(1, len(text) // 4)


def detect_lang(text: str) -> str:
    return "el" if len(GREEK_RE.findall(text)) > 8 else "en"


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!;;?])\s+", text.replace("\n", " "))
    return [p.strip() for p in parts if p.strip()]

