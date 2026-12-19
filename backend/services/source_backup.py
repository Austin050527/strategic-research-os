"""Back up an existing SR-OS database and its persistent attachments before cutover."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

GRAPH_TABLES = ("hlg_nodes", "hlg_relations")
COUNTS = (*GRAPH_TABLES, "documents", "tracks", "conclusion_blocks", "decisions",
          "decision_records", "source_versions", "source_archive_index", "source_reviews")


def size_and_hash(stream):
    h = hashlib.sha256()
    size = 0
    while chunk := stream.read(1024 * 1024):
        h.update(chunk)
        size += len(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def db_stats(con):
    tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not set(GRAPH_TABLES) <= tables or "documents" not in tables:
        raise ValueError("该数据库缺少 SR-OS 文档或 HLG 表，停止备份。")
    counts = {name: con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
              for name in COUNTS if name in tables}
    counts["active_hlg_relations"] = con.execute(
        "SELECT COUNT(*) FROM hlg_relations WHERE status='active'").fetchone()[0]
    return counts


def snapshot_database(db, destination):
    with closing(sqlite3.connect(db.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as source, \
        closing(sqlite3.connect(destination)) as target:
        source.backup(target)
        if target.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("数据库备份未通过 SQLite 完整性检查。")
        target.execute("PRAGMA journal_mode=DELETE")
        return db_stats(target)


def gather_tree(root, folder):
    if root is None:
        return {}
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError(f"{folder} 应当指向目录。")
    result = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"{folder} 存在符号链接，需要明确实际存储目录后再备份。")
        if path.is_file():
            result[f"{folder}/{path.relative_to(root).as_posix()}"] = path
    return result


def required_payloads(con):
    tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    required_blobs = set()
    for table, column in (("source_versions","raw_sha"),("source_archive_index","sha")):
        if table in tables:
            required_blobs.update(row[0] for row in con.execute(
                f"SELECT DISTINCT {column} FROM {table} WHERE {column} IS NOT NULL AND {column} != ''"))
    uploads = set()
    for (raw_path,) in con.execute("SELECT DISTINCT storage_path FROM documents WHERE storage_path != ''"):
        decoded = PurePosixPath(raw_path.replace("\\","/"))
        if "uploads" in decoded.parts:
            uploads.add(decoded.name)
    return required_blobs, uploads


def archived_documents(con, roots, payloads):
    roots = tuple(root.resolve(strict=True) for root in roots)
    if not roots:
        return {}, 0
    mapping, verified = {}, {}
    missing = 0
    for doc_id, storage_path in con.execute("SELECT doc_id, storage_path FROM documents WHERE storage_path!=''"):
        path = Path(storage_path)
        if not path.is_absolute() or not path.is_file():
            missing += 1
            continue
        path = path.resolve()
        if not any(path.is_relative_to(root) for root in roots):
            missing += 1
            continue
        if path not in verified:
            with path.open("rb") as stream:
                sha = size_and_hash(stream)["sha256"]
            name = f"data/source-library/blobs/{sha[:2]}/{sha}"
            payloads.setdefault(name, path)
            verified[path] = name
        mapping[doc_id] = {"file": verified[path], "filename": path.name}
    return mapping, missing


def write_backup(db, library, uploads, output, historical_roots=()):
    output = output.resolve()
    if output.exists():
        raise ValueError("目标备份已存在，请指定新文件名。")
    output.parent.mkdir(parents=True, exist_ok=True)
    for root in (library, uploads):
        if root is not None and output.is_relative_to(root.resolve()):
            raise ValueError("备份输出应在正在备份的附件目录之外。")
    with tempfile.TemporaryDirectory(prefix="sros-snapshot-", dir=output.parent) as scratch:
        work = Path(scratch)
        db_file = work / "sros_v4.db"
        counts = snapshot_database(db,db_file)
        payloads = {"data/sros_v4.db":db_file}
        payloads.update(gather_tree(library,"data/source-library"))
        payloads.update(gather_tree(uploads,"data/uploads"))
        archived_count = 0
        with closing(sqlite3.connect(db_file)) as con:
            needed, legacy = required_payloads(con)
            missing = [sha for sha in needed if f"data/source-library/blobs/{sha[:2]}/{sha}" not in payloads]
            names = {PurePosixPath(name).name for name in payloads if name.startswith("data/uploads/")}
            missing_uploads=legacy-names
            if missing or missing_uploads:
                raise ValueError(f"附件备份不完整：缺少 {len(missing)} 个归档对象和 "
                                 f"{len(missing_uploads)} 个历史上传文件。请找到原卷或旧容器的上传目录。")
            if historical_roots:
                index, missing = archived_documents(con, historical_roots, payloads)
                if missing:
                    raise ValueError(f"有 {missing} 条文档原件路径无法在指定历史资料目录内核实。")
                index_file = work / "document-file-index.json"
                index_file.write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding="utf-8")
                payloads["data/document-file-index.json"] = index_file
                archived_count = len(index)
            con.row_factory = sqlite3.Row
            for table in GRAPH_TABLES:
                path=work/(table+".ndjson")
                with path.open("w",encoding="utf-8",newline="\n") as graph:
                    for row in con.execute(f"SELECT * FROM {table}"):
                        graph.write(json.dumps(dict(row),ensure_ascii=False)+"\n")
                payloads[f"hlg/{path.name}"]=path
        manifest = {"schema":1,"created_at":datetime.now(timezone.utc).isoformat(),"counts":counts,
                    "historical_document_refs":archived_count,"files":{}}
        temporary_archive=work/"backup.zip"
        with zipfile.ZipFile(temporary_archive,"x",zipfile.ZIP_DEFLATED,compresslevel=3) as archive:
            for name, path in sorted(payloads.items()):
                with path.open("rb") as src:
                    manifest["files"][name]=size_and_hash(src)
                archive.write(path,name)
            archive.writestr("manifest.json",json.dumps(manifest,ensure_ascii=False,indent=2))
        if os.name != "nt":
            temporary_archive.chmod(0o600)
        verify_backup(temporary_archive)
        if output.exists():
            raise ValueError("目标路径在备份过程中被占用。")
        temporary_archive.rename(output)
    return manifest


def verify_backup(path):
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != set(manifest["files"]) | {"manifest.json"}:
            raise ValueError("备份清单与归档条目不符。")
        for name, expected in manifest["files"].items():
            with archive.open(name) as stream:
                if size_and_hash(stream) != expected:
                    raise ValueError(f"校验失败：{name}")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",type=Path)
    parser.add_argument("--library",type=Path)
    parser.add_argument("--uploads",type=Path)
    parser.add_argument("--historical-root",type=Path,action="append",default=[])
    parser.add_argument("--output",type=Path)
    parser.add_argument("--verify",type=Path)
    args = parser.parse_args()
    if args.verify:
        result = verify_backup(args.verify)
    elif args.db and args.output:
        result = write_backup(args.db,args.library,args.uploads,args.output,args.historical_root)
    else:
        parser.error("提供 --verify，或提供 --db 与 --output。")
    print(json.dumps({"counts":result["counts"],"historical_document_refs":result.get("historical_document_refs",0),
                      "verified_files":len(result["files"])},ensure_ascii=False))


if __name__ == "__main__":
    main()
