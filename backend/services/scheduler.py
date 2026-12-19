"""Scheduled Sourcing Runner & High-Priority Webhook/Email Alert Dispatcher (Zero-Spam Guarantee)."""

from __future__ import annotations

import os
import re
import uuid
import xml.etree.ElementTree as ET
from typing import Any

import httpx

from backend.agents.impact_analyzer import ImpactAnalyzerAgent
from backend.db.repository import SrosRepository, jdump, jload, utc_now
from backend.services.ingest import fetch_url_content, ingest_material


def _parse_rss_items(xml_text: str, limit: int = 8) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    try:
        root = ET.fromstring(xml_text)
    except Exception:
        return items
    # RSS 2.0 <item> or Atom <entry>
    for node in root.findall(".//item")[:limit]:
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        desc = re.sub(r"<[^>]+>", " ", (node.findtext("description") or "")).strip()
        if title:
            items.append({"title": title, "url": link, "text": desc or title})
    if not items:
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for node in root.findall(".//a:entry", ns)[:limit]:
            title = (node.findtext("a:title", default="", namespaces=ns) or "").strip()
            link_el = node.find("a:link", ns)
            link = (link_el.attrib.get("href", "") if link_el is not None else "").strip()
            summary = re.sub(r"<[^>]+>", " ", (node.findtext("a:summary", default="", namespaces=ns) or "")).strip()
            if title:
                items.append({"title": title, "url": link, "text": summary or title})
    return items


class SourcingAndAlertService:
    def __init__(self, repo: SrosRepository, impact_agent: ImpactAnalyzerAgent):
        self.repo = repo
        self.impact = impact_agent

    def run_source_now(self, source_id: str) -> dict[str, Any]:
        """Fetch a curated info source immediately, respecting daily_cap & silent-noise filtering."""
        with self.repo.connect() as con:
            row = con.execute("SELECT * FROM info_sources WHERE source_id = ?", (source_id,)).fetchone()
            if not row:
                raise ValueError("未找到该信息源")
            src = dict(row)
        track_ids = jload(src["track_ids_json"], ["ai"])
        cap = min(int(src.get("daily_cap") or 20), 10)
        fetched: list[dict[str, str]] = []
        fetch_err = ""

        try:
            url = src["url_or_query"]
            if src["source_type"] == "arxiv":
                api_url = f"http://export.arxiv.org/api/query?search_query={url}&max_results={min(cap, 5)}&sortBy=submittedDate&sortOrder=descending"
                with httpx.Client(timeout=12.0, follow_redirects=True) as client:
                    r = client.get(api_url)
                    r.raise_for_status()
                fetched = _parse_rss_items(r.text, limit=min(cap, 5))
            elif src["source_type"] == "rss":
                with httpx.Client(timeout=12.0, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 SROS-v4"}) as client:
                    r = client.get(url)
                    r.raise_for_status()
                fetched = _parse_rss_items(r.text, limit=min(cap, 5))
            else:
                t, body, warn = fetch_url_content(url)
                if body:
                    fetched = [{"title": t, "url": url, "text": body}]
                else:
                    fetch_err = warn
        except Exception as exc:
            fetch_err = str(exc)

        alerted = 0
        silenced = 0
        duplicates = 0
        for item in fetched[:cap]:
            ing = ingest_material(
                self.repo,
                channel="scheduled",
                title=item["title"],
                text=item["text"],
                source_url=item.get("url", ""),
                source_id=source_id,
                doc_format="url",
                track_ids=track_ids,
                evidence_grade="A-已核实事实" if src["tier"] == 1 else "B-机构自报",
                actor="定时采集引擎",
            )
            if ing.get("duplicate"):
                duplicates += 1
                continue
            if not ing["passed_prefilter"]:
                silenced += 1
                continue
            res = self.impact.analyze_intake(
                intake_id=ing["intake_id"],
                doc_id=ing["doc_id"],
                title=item["title"],
                text=item["text"],
                evidence_grade=ing["evidence_grade"],
                track_ids=track_ids,
            )
            if res["alerted"]:
                alerted += 1
                if res.get("proposal") and res["proposal"]["priority"] == "high":
                    self.dispatch_webhook_if_configured(res["proposal"])
            else:
                silenced += 1

        status_msg = f"ok:{len(fetched)}条(提醒{alerted}/静默{silenced}/去重{duplicates})" if not fetch_err else f"warn:{fetch_err[:80]}"
        with self.repo.connect() as con:
            con.execute(
                "UPDATE info_sources SET last_fetched_at = ?, last_status = ? WHERE source_id = ?",
                (utc_now(), status_msg, source_id),
            )
        return {
            "source_id": source_id,
            "fetched": len(fetched),
            "alerted": alerted,
            "silenced": silenced,
            "duplicates": duplicates,
            "warning": fetch_err,
        }

    def dispatch_webhook_if_configured(self, proposal: dict[str, Any]) -> dict[str, Any]:
        """Push high-priority refutation summary to Feishu Webhook (never sends when zero material change)."""
        webhook_url = (os.getenv("FEISHU_WEBHOOK_URL") or "").strip()
        summary = (
            f"【SR-OS 重要研究变化提醒】议题：{proposal.get('track_id')}｜"
            f"影响类型：{proposal.get('impact_type')}｜"
            f"原因：{proposal.get('reason_and_evidence', {}).get('reason', '')[:120]}"
        )
        delivery = "skipped_unconfigured"
        if webhook_url:
            try:
                payload = {
                    "msg_type": "text",
                    "content": {"text": f"{summary}\n请打开战略研究工作台「变化提醒」审阅 Diff 并确认升格。"},
                }
                with httpx.Client(timeout=8.0) as client:
                    r = client.post(webhook_url, json=payload)
                    r.raise_for_status()
                delivery = "sent"
            except Exception as exc:
                delivery = f"failed:{str(exc)[:80]}"
        with self.repo.connect() as con:
            con.execute(
                """
                INSERT INTO alert_rules_and_logs (record_id, record_kind, channel, trigger_level, config_json, payload_summary, delivery_status)
                VALUES (?, 'log', 'feishu_webhook', 'high', '{}', ?, ?)
                """,
                (f"al-{uuid.uuid4().hex[:8]}", summary, delivery),
            )
        return {"delivery_status": delivery, "summary": summary}

    def list_alert_logs(self, limit: int = 20) -> list[dict[str, Any]]:
        with self.repo.connect() as con:
            return [
                dict(r)
                for r in con.execute(
                    "SELECT * FROM alert_rules_and_logs WHERE record_kind = 'log' ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            ]
