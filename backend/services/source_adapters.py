"""Public source adapters for the cloud research archive."""
from __future__ import annotations

import hashlib
import ipaddress
import json
import re
import socket
import threading
import time
from dataclasses import dataclass, field
from datetime import date
from email.utils import parsedate_to_datetime
from urllib import robotparser
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import httpx
from lxml import etree, html

USER_AGENT = "StrategicResearchOS/1.0 (research source reader)"
MAX_BYTES = 200_000_000
MAX_DISCOVERY_BYTES = 8_000_000


def digest(text: bytes | str) -> str:
    return hashlib.sha256(text.encode("utf-8") if isinstance(text, str) else text).hexdigest()


def normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def canonical_url(value: str) -> str:
    value = value.strip()
    if not value:
        return ""
    parsed = urlsplit(value)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("仅允许公开 HTTP/HTTPS 来源。")
    if parsed.port not in {None, 80, 443}:
        raise ValueError("信源仅支持标准 Web 端口。")
    query = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid", "spm"}]
    return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path or "/", urlencode(query), ""))


def public_host(url: str, hosts: set[str]) -> None:
    parsed = urlsplit(canonical_url(url))
    hostname = parsed.hostname
    if hostname not in hosts:
        raise ValueError(f"跳转或附件不在来源域名白名单：{hostname}")
    for resolution in socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80)):
        if not ipaddress.ip_address(resolution[4][0]).is_global:
            raise ValueError("来源域名解析到非公网地址。")


def published(value: str) -> str:
    value = normalized(value)
    try:
        return date.fromisoformat(value[:10]).isoformat()
    except ValueError:
        try:
            return parsedate_to_datetime(value).date().isoformat()
        except (ValueError, TypeError, OverflowError):
            return ""


@dataclass
class Material:
    title: str
    url: str
    text: str = ""
    kind: str = "metadata"
    published_at: str = ""
    identifier: str = ""
    format: str = "md"
    raw: bytes = b""
    assets: list[str] = field(default_factory=list)
    content_type: str = ""


def html_material(raw: bytes, url: str) -> Material:
    doc = html.document_fromstring(raw, parser=html.HTMLParser(no_network=True))
    meta = {el.get("property", el.get("name", "")).lower(): el.get("content", "")
            for el in doc.xpath("//head/meta")}
    title = normalized(meta.get("og:title") or doc.xpath("string(//h1[1])") or doc.xpath("string(//title)"))
    when = published(meta.get("article:published_time", "") or doc.xpath("string(//time[1]/@datetime)"))
    identifier = meta.get("citation_doi", "") or meta.get("dc.identifier", "")
    for el in list(doc.xpath("//script|//style|//nav|//footer|//template|//form|//*[@role='navigation']")):
        if el.getparent() is not None:
            el.drop_tree()
    body = doc.xpath("//article|//main|//*[@role='main']") or doc.xpath("//body")
    content = max(body, key=lambda item: len(item.text_content()), default=doc)
    paragraphs = [" ".join(block.text_content().split()) for block in content.xpath(
        ".//h1|.//h2|.//h3|.//h4|.//p|.//li[not(.//p)]|.//tr|.//blockquote[not(.//p)]")]
    text = "\n\n".join(dict.fromkeys(p for p in paragraphs if p))
    if not text:
        text = normalized(content.text_content())
    kind = "body" if len(normalized(text)) >= 350 else "metadata"
    if kind == "metadata":
        text = meta.get("description") or meta.get("og:description") or text
    links = []
    for link in content.xpath(".//a[@href]"):
        href = urljoin(url, link.get("href"))
        if urlsplit(href).path.lower().endswith((".pdf", ".txt", ".md", ".docx")):
            links.append(href)
    return Material(title or url, url, text, kind, when, identifier, "html", raw, list(dict.fromkeys(links))[:8])


def feed_items(raw: bytes, base: str) -> list[Material]:
    parser = etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
    root = etree.fromstring(raw, parser)
    if root.getroottree().docinfo.doctype:
        raise ValueError("不接受包含文档类型声明的订阅源。")
    if root.tag.rsplit("}", 1)[-1] not in {"feed", "rss", "RDF"}:
        raise ValueError("来源没有返回 RSS 或 Atom。")
    result = []
    for node in (el for el in root.iter() if isinstance(el.tag,str) and el.tag.rsplit("}", 1)[-1] in {"item", "entry"}):
        fields = {}
        links = []
        for child in node:
            if not isinstance(child.tag, str):
                continue
            name = child.tag.rsplit("}", 1)[-1]
            if name in {"link", "enclosure"}:
                url = child.get("href") or child.get("url") or (child.text or "")
                if url and child.get("rel") not in {"self", "related"}:
                    links.append((name, urljoin(base, url.strip())))
            fields.setdefault(name, normalized("".join(child.itertext())))
        page = next((href for name, href in links if name == "link"), "")
        if not page:
            continue
        result.append(Material(fields.get("title") or page, page,
                               re.sub(r"<[^>]+>", " ", fields.get("summary") or fields.get("description") or ""),
                               "metadata", published(fields.get("published") or fields.get("pubDate") or fields.get("updated", "")),
                               fields.get("doi", ""), assets=[href for name, href in links if name == "enclosure"]))
    return result


def listing_links(raw: bytes, url: str, hostnames: set[str], path_prefix: str, keywords: list[str]) -> list[Material]:
    tree = html.document_fromstring(raw, parser=html.HTMLParser(no_network=True))
    for el in list(tree.xpath("//nav|//footer|//script|//style")):
        if el.getparent() is not None:
            el.drop_tree()
    root_path = urlsplit(url).path.rstrip("/")
    selectors = tree.xpath("//main//a[@href]|//article//a[@href]") or tree.xpath("//body//a[@href]")
    records = {}
    for anchor in selectors:
        label = normalized(anchor.text_content())
        if len(label) < 6:
            continue
        try:
            link = canonical_url(urljoin(url, anchor.get("href")))
        except ValueError:
            continue
        p = urlsplit(link)
        if p.hostname not in hostnames or p.path.rstrip("/") == root_path or not p.path.startswith(path_prefix):
            continue
        if any(seg in p.path.lower().split("/") for seg in ("login", "account", "subscribe", "contact", "privacy", "tag", "category", "search")):
            continue
        if keywords and not any(word.casefold() in (label + " " + p.path).casefold() for word in keywords):
            continue
        records.setdefault(link, Material(label, link))
    return list(records.values())


class PublicReader:
    def __init__(self):
        self.lock = threading.Lock()
        self.host_at = {}
        self.robots = {}

    def request(self, client, url, hosts, *, headers=None, limit=MAX_DISCOVERY_BYTES, robots=True):
        for _ in range(5):
            public_host(url, hosts)
            parsed = urlsplit(url)
            if robots and not self.allowed(client, url, hosts):
                raise PermissionError("来源站点的 robots.txt 不允许采集该页面。")
            with self.lock:
                due = self.host_at.get(parsed.hostname, 0)
                wait = due - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
                self.host_at[parsed.hostname] = time.monotonic() + 1
            with client.stream("GET", url, headers=headers) as response:
                if response.is_redirect and response.headers.get("location"):
                    url = urljoin(url, response.headers["location"])
                    continue
                if response.status_code == 304:
                    return url, response.headers, b"", 304
                if not robots and response.status_code in {401, 403, 404, 410}:
                    return url, response.headers, b"", response.status_code
                response.raise_for_status()
                data = bytearray()
                for chunk in response.iter_bytes():
                    data.extend(chunk)
                    if len(data) > limit:
                        raise ValueError("来源文件超过当前采集大小限制。")
                return url, response.headers, bytes(data), response.status_code
        raise ValueError("来源重定向次数超限。")

    def allowed(self, client, url, hosts):
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        cached = self.robots.get(origin)
        if cached and time.monotonic() - cached[0] < 3600:
            return cached[1].can_fetch(USER_AGENT, url)
        _, _, raw, status = self.request(client, origin + "/robots.txt", hosts, limit=512_000, robots=False)
        rules = robotparser.RobotFileParser()
        if status in {401, 403}:
            rules.disallow_all = True
        elif status in {404, 410}:
            rules.allow_all = True
        else:
            rules.parse(raw.decode("utf-8", errors="replace").splitlines())
        self.robots[origin] = (time.monotonic(), rules)
        return rules.can_fetch(USER_AGENT, url)


def release_items(raw: bytes) -> list[Material]:
    result = []
    for row in json.loads(raw):
        if row.get("draft") or row.get("prerelease") or not row.get("html_url"):
            continue
        result.append(Material(row.get("name") or row["tag_name"], row["html_url"], row.get("body") or "",
                               "body" if row.get("body") else "metadata",
                               published(row.get("published_at") or ""), content_type="release"))
    return result


def edgar_items(raw: bytes) -> list[Material]:
    data = json.loads(raw)
    fields = data["filings"]["recent"]
    result = []
    for idx, form in enumerate(fields["form"]):
        if form not in {"10-K", "10-Q", "8-K", "20-F", "6-K", "10-K/A", "10-Q/A", "8-K/A"}:
            continue
        accession = fields["accessionNumber"][idx]
        document = fields["primaryDocument"][idx]
        if not document:
            continue
        url = f"https://www.sec.gov/Archives/edgar/data/{int(data['cik'])}/{accession.replace('-', '')}/{document}"
        result.append(Material(f"{data['name']} · {form} · {accession}", url, published_at=fields["filingDate"][idx],
                               identifier="sec:" + accession, content_type="filing"))
    return result
