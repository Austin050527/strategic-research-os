"""Multi-format Ingestion (PDF/DOCX/MD/TXT/URL/Note), Deduplication & Zero-LLM Deterministic Pre-Filter."""

from __future__ import annotations

import hashlib
import os
import pathlib
import re
import uuid
from typing import Any
from urllib.parse import urlparse, urlunparse

import httpx

from backend.db.repository import SrosRepository, jdump

UPLOAD_DIR = pathlib.Path(os.environ["SROS_UPLOAD_DIR"]) if os.getenv("SROS_UPLOAD_DIR") else pathlib.Path(__file__).resolve().parent.parent / "uploads"

# Zero-LLM deterministic fluff / PR boilerplate detection
PR_FLUFF_PATTERNS = [
    r"品牌焕新",
    r"季度\s*UI\s*微调",
    r"峰会.*圆满落幕",
    r"开启.*新时代",
    r"诚邀.*加盟",
    r"招商加盟",
    r"限时特惠",
    r"品牌形象升级",
    r"常规版本维护",
    r"热烈祝贺.*获奖",
    r"携手共创美好未来",
]

EVIDENCE_DENSITY_HINTS = [
    r"\d+(?:\.\d+)?%",
    r"\$\d+",
    r"\d+\s*(?:亿|万|倍|个月|年|x|X|W|kW)",
    r"DPI|TVPI|MOIC|CapEx|PXRD|XRD|DFT|TEA|PFAS|SaaS|ELN|SDL|HLG|API",
    r"复核|实验|审计|合同|毛利|折旧|中试|认证|误判|反例|成本|周期|并购|估值|量产|付费|稀释|负样本|表征",
]


def normalize_url(url: str) -> str:
    if not url:
        return ""
    p = urlparse(url.strip())
    clean_q = "&".join(
        seg for seg in p.query.split("&") if seg and not seg.lower().startswith(("utm_", "spm=", "from=", "fbclid="))
    )
    return urlunparse((p.scheme.lower() or "https", p.netloc.lower(), p.path.rstrip("/"), "", clean_q, ""))


def content_fingerprint(title: str, text: str) -> str:
    norm = re.sub(r"\s+", "", (title + text[:2000]).lower())
    return hashlib.sha256(norm.encode("utf-8", errors="ignore")).hexdigest()[:24]


def deterministic_prefilter(title: str, text: str, channel: str = "scheduled") -> tuple[bool, str]:
    """
    Zero-LLM deterministic gate.
    Returns (passed: bool, reason: str).
    Note: User manual uploads & personal notes ALWAYS bypass fluff rejection so LatentConnection can evaluate them honestly.
    """
    if channel in ("manual_file", "manual_url", "manual_text", "personal_note"):
        if len((title + text).strip()) < 6:
            return False, "输入内容过短（少于 6 个字符），请补充有效信息。"
        return True, ""

    combined = f"{title}\n{text}"
    if len(combined.strip()) < 35:
        return False, "确定性预清洗拦截：文本过短，缺乏事实与数据密度。"
    fluff_hits = [pat for pat in PR_FLUFF_PATTERNS if re.search(pat, combined, re.IGNORECASE)]
    ev_hits = [pat for pat in EVIDENCE_DENSITY_HINTS if re.search(pat, combined, re.IGNORECASE)]
    if fluff_hits and len(ev_hits) <= 1:
        return False, "确定性预清洗拦截：命中公关/营销通稿模式且缺乏一手数据或机制增量，已静默归档。"
    if len(ev_hits) == 0 and len(combined) < 160:
        return False, "确定性预清洗拦截：无量化数据、案例实证或机制约束关键词，判定为低信息密度资讯。"
    return True, ""


def extract_text_from_upload(filename: str, raw_bytes: bytes) -> tuple[str, str, str]:
    """Extract clean text from PDF / DOCX / MD / TXT. Returns (text, fmt, warning)."""
    ext = pathlib.Path(filename).suffix.lower().lstrip(".") or "txt"
    warning = ""
    if ext in ("md", "txt", "json", "csv"):
        return raw_bytes.decode("utf-8", errors="ignore")[:30000], ext, ""
    if ext == "pdf":
        try:
            import io
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(raw_bytes))
            pages = []
            for idx, pg in enumerate(reader.pages[:25]):
                pt = (pg.extract_text() or "").strip()
                if pt:
                    pages.append(f"[第 {idx + 1} 页]\n{pt}")
            text = "\n\n".join(pages)[:30000]
            if not text:
                warning = "PDF 未提取到可选中文本（可能为扫描件），建议 OCR 后再上传。"
            return text, "pdf", warning
        except Exception as exc:
            return "", "pdf", f"PDF 解析失败：{exc}"
    if ext == "docx":
        try:
            import io
            from docx import Document
            doc = Document(io.BytesIO(raw_bytes))
            parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            for tbl in doc.tables[:20]:
                for row in tbl.rows:
                    cells = [c.text.strip() for c in row.cells if c.text.strip()]
                    if cells:
                        parts.append(" | ".join(cells))
            return "\n".join(parts)[:30000], "docx", ""
        except Exception as exc:
            return "", "docx", f"Word 解析失败：{exc}"
    return raw_bytes.decode("utf-8", errors="ignore")[:20000], ext, "非标准文本格式，已按纯文本尝试提取。"


def fetch_url_content(url: str) -> tuple[str, str, str]:
    """Fetch web page & strip boilerplate HTML. Returns (title, text, warning)."""
    norm = normalize_url(url)
    try:
        with httpx.Client(timeout=12.0, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 SROS-v4/1.0"}) as client:
            r = client.get(norm)
            r.raise_for_status()
            html = r.text
        m_t = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
        title = re.sub(r"\s+", " ", m_t.group(1)).strip() if m_t else norm
        body = re.sub(r"<(script|style|nav|footer|header)[^>]*>.*?</\1>", " ", html, flags=re.IGNORECASE | re.DOTALL)
        body = re.sub(r"<[^>]+>", " ", body)
        body = re.sub(r"\s+", " ", body).strip()[:24000]
        if len(body) < 80:
            return title, body, "该网页正文较短（可能需登录或客户端渲染），建议直接粘贴正文。"
        return title, body, ""
    except Exception as exc:
        return norm, "", f"网页直连抓取失败（{exc}），请直接粘贴正文内容。"


def ingest_material(
    repo: SrosRepository,
    *,
    channel: str,
    title: str,
    text: str,
    source_url: str = "",
    source_id: str | None = None,
    doc_format: str = "txt",
    track_ids: list[str] | None = None,
    evidence_grade: str = "",
    actor: str = "Austin",
    raw_bytes: bytes | None = None,
    filename: str = "",
) -> dict[str, Any]:
    """Persist intake item + document (with dedup & zero-LLM prefilter)."""
    norm_url = normalize_url(source_url)
    fp = content_fingerprint(title, text)
    intake_id = f"intake-{uuid.uuid4().hex[:10]}"
    doc_id = f"DOC-V4-{uuid.uuid4().hex[:8]}"
    grade = evidence_grade or ("D-内部观点" if channel == "personal_note" else "B-机构自报")
    if re.search(r"nature|science|arxiv|prx|chem\.?\s*mater|审计|复核|财报|10-k|年报", f"{title} {text[:800]}", re.IGNORECASE):
        if channel != "personal_note" and not evidence_grade:
            grade = "A-已核实事实"

    # Dedup check
    with repo.connect() as con:
        dup = con.execute(
            "SELECT doc_id, title FROM documents WHERE content_hash = ? OR (source_url != '' AND source_url = ?)",
            (fp, norm_url),
        ).fetchone()
        if dup and channel == "scheduled":
            con.execute(
                """
                INSERT INTO intake_items (intake_id, channel, source_id, doc_id, raw_title, pipeline_status, prefilter_reason, created_by)
                VALUES (?, ?, ?, ?, ?, 'prefilter_rejected', 'URL 或内容指纹重复，已自动去重静默归档。', ?)
                """,
                (intake_id, channel, source_id, dup["doc_id"], title, actor),
            )
            return {
                "intake_id": intake_id,
                "doc_id": dup["doc_id"],
                "duplicate": True,
                "passed_prefilter": False,
                "prefilter_reason": "URL 或内容指纹重复，已自动去重静默归档。",
            }

    passed, reason = deterministic_prefilter(title, text, channel)
    storage_path = ""
    if raw_bytes and filename:
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        safe_name = f"{doc_id}_{re.sub(r'[^0-9A-Za-z._\u4e00-\u9fff-]', '_', filename)}"
        sp = UPLOAD_DIR / safe_name
        sp.write_bytes(raw_bytes)
        storage_path = str(sp)

    with repo.connect() as con:
        con.execute(
            """
            INSERT INTO documents
            (doc_id, entity_id, track_ids_json, title, source_url, storage_path, doc_format, content_hash,
             full_text, excerpt, evidence_grade, published_at)
            VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, date('now'))
            """,
            (
                doc_id,
                jdump(track_ids or ["ai", "studio", "ai4m"]),
                title.strip() or "未命名投入资料",
                norm_url,
                storage_path,
                doc_format,
                fp,
                text[:28000],
                text[:420],
                grade,
            ),
        )
        con.execute(
            "INSERT INTO documents_fts (doc_id, title, excerpt, full_text) VALUES (?, ?, ?, ?)",
            (doc_id, title.strip(), text[:420], text[:12000]),
        )
        con.execute(
            """
            INSERT INTO intake_items (intake_id, channel, source_id, doc_id, raw_title, pipeline_status, prefilter_reason, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                intake_id,
                channel,
                source_id,
                doc_id,
                title.strip() or "未命名投入资料",
                "ingested" if passed else "prefilter_rejected",
                reason,
                actor,
            ),
        )
    return {
        "intake_id": intake_id,
        "doc_id": doc_id,
        "duplicate": False,
        "passed_prefilter": passed,
        "prefilter_reason": reason,
        "evidence_grade": grade,
    }
