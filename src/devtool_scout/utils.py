import hashlib
from urllib.parse import urlsplit, urlunsplit

import tiktoken


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower() or "https"
    netloc = parts.netloc.lower()
    path = parts.path or "/"
    return urlunsplit((scheme, netloc, path, parts.query, ""))


def url_hash(url: str) -> str:
    return hashlib.sha256(normalize_url(url).encode("utf-8")).hexdigest()


def truncate_text(text: str, max_tokens: int) -> str:
    if not text or max_tokens <= 0:
        return ""
    encoding = tiktoken.get_encoding("cl100k_base")
    tokens = encoding.encode(text, disallowed_special=())
    return encoding.decode(tokens[:max_tokens])
