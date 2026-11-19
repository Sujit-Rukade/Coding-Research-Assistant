import hashlib
import ipaddress
import socket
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


def is_safe_fetch_url(url: str) -> bool:
    """Reject URLs that could reach non-public hosts (SSRF guard).

    Allows only http(s) URLs whose hostname resolves exclusively to public
    IP addresses. Fails closed: unresolvable or private/reserved/loopback/
    link-local/multicast targets are refused.
    """
    try:
        parts = urlsplit(url.strip())
        if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
            return False
        infos = socket.getaddrinfo(parts.hostname, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if (
                ip.is_private
                or ip.is_loopback
                or ip.is_link_local
                or ip.is_reserved
                or ip.is_multicast
                or ip.is_unspecified
            ):
                return False
        return bool(infos)
    except (OSError, ValueError):
        return False
