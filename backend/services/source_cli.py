"""Initialize, probe, and import the SR-OS research source archive."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from backend.db.repository import SrosRepository
from backend.services.ingest import extract_text_from_upload
from backend.services.source_adapters import MAX_BYTES, Material, canonical_url, digest
from backend.services.source_system import SourceSystem, stamp, dump


def load_entries(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def imported_metadata(base):
    matches = {}
    for name in ("战略材料本地复核.json", "精选战略研究材料.json", "文献16类映射.json"):
        file = base / name
        if file.is_file():
            for row in load_entries(file):
                filename = Path(row.get("file", "").replace("\\", "/")).name
                if filename:
                    matches[filename.casefold()] = row
    return matches


def identify(path, parsed, metadata):
    original = re.search(r"^原文件：(.+)$", parsed, re.M)
    name = original.group(1).strip() if original else path.name
    row = metadata.get(name.casefold()) or metadata.get(re.sub(r"^[AFCDR]\d{2}_", "", name).casefold()) or {}
    link = re.search(r"^来源：\s*<(https?://[^>]+)>", parsed, re.M)
    url = (link.group(1) if link else "") or row.get("source_url") or row.get("url") or ""
    try:
        url = canonical_url(url)
    except ValueError:
        url = ""
    headline = re.search(r"^# (.+)$", parsed, re.M)
    title = (headline.group(1).strip() if headline else "") or row.get("title") or path.stem
    prefix = re.match(r"^([AFCDR]\d{2})[_ -]", name)
    sid = row.get("source_id") or (prefix.group(1) if prefix else "legacy")
    fields = {"filename":name, "primary_type":row.get("primary_type",""),
              "topics":[item.get("id") for item in row.get("matched_types",[]) if item.get("id")],
              "theories":row.get("theory_mentions",[]), "source_status":row.get("source_status")}
    return sid,url,title,fields


def import_flat(system, folder, metadata_root):
    from concurrent.futures import ThreadPoolExecutor
    metadata = imported_metadata(metadata_root)
    known = {s["source_id"]:s for s in system.dashboard()["items"]}
    paths = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in {".md",".pdf",".txt",".docx"})
    with system.repo.connect() as con:
        seen = {r["filename"]:(r["sha"],r["size"]) for r in con.execute("SELECT filename,sha,size FROM source_archive_index")}
    def read(path):
        if path.stat().st_size > MAX_BYTES:
            raise ValueError("材料超过 200 MB：" + path.name)
        raw = path.read_bytes()
        if path.suffix.lower() in {".md",".txt"}:
            return raw, raw.decode("utf-8-sig",errors="replace")
        text,_,_=extract_text_from_upload(path.name,raw)
        return raw,text
    changes=0
    with ThreadPoolExecutor(max_workers=8) as pool:
        for i,(path,(raw,parsed)) in enumerate(zip(paths,pool.map(read,paths)),1):
            sha=digest(raw)
            if seen.get(path.name)==(sha,len(raw)):
                continue
            sid,url,title,fields=identify(path,parsed,metadata)
            src=known.get(sid,{})
            kind="metadata" if "网页快照正文有限" in parsed[:2000] or not parsed.strip() else "body"
            text=parsed
            if path.suffix.lower()==".md" and "\n\n" in parsed:
                # Keep the full uploaded file as the original. Ignore its generated
                # source header for version deduplication across mirrored pages.
                text=re.sub(r"\A# [^\n]+\n\s*(?:原文件|来源|作者|发布日期)：[^\n]*(?:\n\s*(?:原文件|来源|作者|发布日期)：[^\n]*)*\n\s*","",parsed)
            _,vid=system.archive(Material(title,url,text,kind,format=path.suffix[1:].lower(),raw=raw),
                {"source_id":sid,"group_key":src.get("group_key","other"),
                 "track_ids_json":dump(src.get("track_ids",["ai","studio","ai4m"]))},src,legacy=fields)
            with system.repo.connect() as con:
                con.execute("""INSERT INTO source_archive_index VALUES(?,?,?,?,?,?)
                    ON CONFLICT(filename) DO UPDATE SET source_id=excluded.source_id,sha=excluded.sha,size=excluded.size,
                    version_id=excluded.version_id,legacy_json=excluded.legacy_json""",
                    (path.name,sid,sha,len(raw),vid,dump(fields)))
            changes+=1
            if i%100==0:
                print(f"Imported {i}/{len(paths)}",flush=True)
    return {"files":len(paths),"updated":changes,"archive_rows":system.dashboard()["summary"]["archived_files"]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",type=Path,required=True,help="Existing SR-OS SQLite database, use a copy for initial rollout")
    parser.add_argument("--library",type=Path,required=True)
    parser.add_argument("--import-folder",type=Path)
    parser.add_argument("--metadata",type=Path)
    parser.add_argument("--activate-core",action="store_true",help="Probe public sources and enable only healthy core entries")
    args=parser.parse_args()
    if not args.db.is_file():
        parser.error("--db must point to an existing SR-OS database")
    system=SourceSystem(SrosRepository(args.db),root=args.library)
    system.setup()
    if args.import_folder:
        print(dump(import_flat(system,args.import_folder,args.metadata or args.import_folder.parent)),flush=True)
    if args.activate_core:
        for sid,result in system.activate_core():
            print(dump({"source_id":sid,"result":result}),flush=True)


if __name__=="__main__":
    main()
