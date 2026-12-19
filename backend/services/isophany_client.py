"""Isophany AI HLG Pipeline API Client (matches D:\\desktop\\api_test /v1/stage2/hlg contract)."""

from __future__ import annotations

import os
import pathlib
import time
from typing import Any

import httpx

from backend.db.repository import VALID_REL_TYPES

DEFAULT_HIERARCHY_PATH = pathlib.Path(r"D:\desktop\api_test\hierarchy.json")


class IsophanyHLGClient:
    def __init__(self, api_base: str | None = None, api_key: str | None = None):
        self.api_base = (api_base or os.getenv("ISOPHANY_API_BASE") or "https://app.isophanyai.com/api").rstrip("/")
        self.api_key = (api_key or os.getenv("ISOPHANY_API_KEY") or "").strip()

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def extract_from_file(
        self,
        file_path: pathlib.Path,
        hierarchy_path: pathlib.Path | None = None,
        model: str = "gpt-4o",
        timeout_sec: int = 90,
    ) -> dict[str, Any]:
        """Submit a document to Isophany /v1/stage2/hlg and poll /v1/jobs/<job_id> with retry."""
        if not self.configured:
            return {"ok": False, "mode": "fallback_local", "reason": "ISOPHANY_API_KEY not configured"}
        h_path = hierarchy_path or DEFAULT_HIERARCHY_PATH
        if not h_path.exists():
            return {"ok": False, "mode": "fallback_local", "reason": f"hierarchy file missing: {h_path}"}

        headers = {"Authorization": f"Bearer {self.api_key}"}
        last_err = ""
        for attempt in range(2):
            try:
                with httpx.Client(timeout=30.0) as client:
                    with open(h_path, "rb") as hf, open(file_path, "rb") as df:
                        files = {
                            "hierarchy_file": (h_path.name, hf, "application/json"),
                            "documents": (file_path.name, df, "application/octet-stream"),
                        }
                        resp = client.post(
                            f"{self.api_base}/v1/stage2/hlg",
                            headers=headers,
                            files=files,
                            data={"model": model},
                        )
                    resp.raise_for_status()
                    job = resp.json()
                    job_id = job.get("job_id") or job.get("id")
                    if not job_id:
                        return {"ok": True, "mode": "isophany_sync", "raw": job, "edges": self._validate_edges(job)}
                    deadline = time.time() + timeout_sec
                    while time.time() < deadline:
                        jr = client.get(f"{self.api_base}/v1/jobs/{job_id}", headers=headers)
                        jr.raise_for_status()
                        jd = jr.json()
                        st = str(jd.get("status", "")).lower()
                        if st in ("completed", "done", "succeeded"):
                            return {"ok": True, "mode": "isophany_live", "job_id": job_id, "raw": jd, "edges": self._validate_edges(jd)}
                        if st in ("failed", "error"):
                            last_err = str(jd.get("error") or "Isophany job failed")
                            break
                        time.sleep(2.0)
            except Exception as exc:
                last_err = str(exc)
                time.sleep(1.5 * (attempt + 1))
        return {"ok": False, "mode": "fallback_local", "reason": last_err or "Isophany timeout"}

    @staticmethod
    def _validate_edges(payload: dict[str, Any]) -> list[dict[str, Any]]:
        """Deterministic HLG Schema Gate: enforce 8 valid relation types + non-empty explanation + grade protection."""
        raw_edges = payload.get("edges") or payload.get("relations") or payload.get("result", {}).get("edges") or []
        valid = []
        for e in raw_edges:
            rtype = e.get("relation_type") or e.get("type") or "Signals"
            if rtype not in VALID_REL_TYPES:
                continue
            exp = (e.get("explanation_cn") or e.get("explanation") or "").strip()
            if not exp:
                continue
            grade = e.get("evidence_grade") or "B-机构自报"
            if grade == "A-已核实事实" and e.get("is_self_reported"):
                grade = "B-机构自报"
            tau = e.get("rationale_tau") or {
                "mechanism": exp[:140],
                "preconditions": "待结合机构背景与样本范围复核成立前提。",
                "invalidation_trigger": "若独立第三方反事实复核推翻上述实证结果。",
            }
            valid.append({
                "source_cn": e.get("source_cn") or e.get("source") or "新情报信号",
                "target_cn": e.get("target_cn") or e.get("target") or "研究议题锚点",
                "relation_type": rtype,
                "explanation_cn": exp,
                "quote_snippet": (e.get("quote_snippet") or exp)[:260],
                "evidence_grade": grade,
                "rationale_tau": tau,
            })
        return valid
