"""Fetch only allowlisted public HTTPS hosts; robots, byte limits and no redirects bound ingestion."""

import hashlib
import ipaddress
import socket
import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

AGENT = "ParcelResearchBot/0.1 (+https://github.com/jatinmallarapu/RevenueOperationsCopilot)"


def validate_url(url: str, allowed_hosts: set[str]):
    p = urlparse(url)
    if (
        p.scheme != "https"
        or not p.hostname
        or p.hostname not in allowed_hosts
        or p.username
        or p.password
        or p.port not in (None, 443)
    ):
        raise ValueError("Only configured public HTTPS hosts on port 443 may be fetched")
    ips = {r[4][0] for r in socket.getaddrinfo(p.hostname, 443)}
    if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips):
        raise ValueError("Private or reserved addresses are forbidden")
    return p


class Web:
    def __init__(self, cache, allowed_hosts):
        self.cache, self.allowed_hosts = cache, set(allowed_hosts)
        cache.mkdir(parents=True, exist_ok=True)
        self.last = 0.0

    def fetch(self, url: str):
        p = validate_url(url, self.allowed_hosts)
        path = self.cache / (hashlib.sha256(url.encode()).hexdigest() + ".txt")
        if path.exists() and time.time() - path.stat().st_mtime < 86400:
            return path.read_text(encoding="utf-8")
        time.sleep(max(0, 1 - (time.monotonic() - self.last)))
        with httpx.Client(timeout=15, follow_redirects=False, headers={"User-Agent": AGENT}) as c:
            robots = c.get(f"https://{p.netloc}/robots.txt")
            if robots.status_code not in (200, 404):
                raise ValueError("Cannot establish robots permission")
            rp = RobotFileParser()
            rp.parse(robots.text.splitlines() if robots.status_code == 200 else [])
            if robots.status_code == 200 and not rp.can_fetch(AGENT, url):
                raise PermissionError("robots.txt disallows fetch")
            with c.stream("GET", url) as r:
                r.raise_for_status()
                if "text/html" not in r.headers.get("content-type", ""):
                    raise ValueError("Expected an HTML page")
                content = bytearray()
                for chunk in r.iter_bytes():
                    content.extend(chunk)
                    if len(content) > 1_000_000:
                        raise ValueError("Page exceeds byte budget")
        self.last = time.monotonic()
        soup = BeautifulSoup(bytes(content), "html.parser")
        for tag in soup(["script", "style", "nav", "footer"]):
            tag.decompose()
        text = " ".join(soup.stripped_strings)[:30000]
        path.write_text(text, encoding="utf-8")
        return text
