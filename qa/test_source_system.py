from datetime import datetime
from pathlib import Path
import sqlite3
import zipfile

import pytest

from backend.db.repository import SrosRepository
from backend.services.source_adapters import Material, feed_items
from backend.services.source_system import BEIJING, SourceSystem, next_time


@pytest.fixture
def system(tmp_path):
    db = tmp_path / "sros.db"
    schema = Path(__file__).parents[1] / "backend/db/schema_sqlite.sql"
    with sqlite3.connect(db) as con:
        con.executescript(schema.read_text(encoding="utf-8"))
    source = SourceSystem(SrosRepository(db), root=tmp_path / "data")
    source.setup()
    return source


def test_catalog_and_time(system):
    assert len(system.dashboard()["items"]) == 66
    monday = datetime(2026, 12, 14, 9, 1, tzinfo=BEIJING)
    assert next_time("0 9 * * 1,4", monday) == "2026-12-17T01:00:00+00:00"
    assert next_time("0 8,20 * * *", monday) == "2026-12-14T12:00:00+00:00"


def test_manual_review_does_not_fetch(system):
    before = next(row for row in system.dashboard()["items"] if row["source_id"] == "P05")
    assert before["next_at"] and before["source_type"] == "manual"
    system.record_manual_review("P05")
    after = next(row for row in system.dashboard()["items"] if row["source_id"] == "P05")
    assert after["last_success"] and after["next_at"] >= before["next_at"]


def test_mirror_revision_and_export(system):
    src = system.get_source("C01")
    item = Material("Example", "https://openai.com/index/example?utm_source=rss", "Experiment results in the initial text", "body")
    assert system.archive(item, src, {})[0] == 1
    assert system.archive(item, system.get_source("C02"), {})[0] == 0
    item.text = "Experiment results in the revised text"
    _, vid = system.archive(item, src, {})
    assert len(system.document(vid)["versions"]) == 2
    with system.export({"q": "Example"}) as output, zipfile.ZipFile(output) as archive:
        assert len(archive.namelist()) == 2
        assert all("/" not in file and file.endswith(".md") for file in archive.namelist())


def test_review_version_and_rollback(system):
    quote = "The study found that workers completed the comparable tasks with fewer hours in the treatment group."
    src = system.get_source("C01")
    body = quote + " The study analyzed independent measurements for all observed tasks and compared groups over a full deployment period."
    _, vid = system.archive(Material("Productivity", "https://openai.com/index/example", body, "body"), src, {})
    rid = system.document(vid)["review"]["id"]
    draft = {"question":"任务用时如何变化？", "claim":"干预组较快", "topic":6,
             "argument":"对比两个组", "mechanism":"减少操作步骤", "preconditions":"相同任务口径",
             "invalidation":"复核成本超过节省", "relation_type":"Validates", "quote":"An invention unsupported by the source"}
    with pytest.raises(ValueError):
        system.save_draft(rid, draft)
    system.save_draft(rid, draft | {"quote": quote})
    with system.repo.connect() as con:
        assert con.execute("SELECT COUNT(*) FROM hlg_relations").fetchone()[0] == 0
    assert len(system.review(rid, "approve")["relation_ids"]) == 2
    with system.repo.connect() as con:
        assert con.execute("SELECT COUNT(*) FROM hlg_relations WHERE status='active' AND evidence_grade LIKE 'B-%'").fetchone()[0] == 2
    system.review(rid, "rollback")
    with system.repo.connect() as con:
        assert con.execute("SELECT COUNT(*) FROM hlg_relations WHERE status='active'").fetchone()[0] == 0
    assert {entry["action"] for entry in system.review_history(rid)} == {"draft", "approve", "rollback"}


def test_scheduled_retry_and_restart(system, monkeypatch):
    params = {"source_id":"C01", "name":"Test", "source_type":"rss", "url_or_query":"https://openai.com/feed",
              "tier":1, "track_ids":["ai"], "cron_expr":"0 9 * * *", "daily_cap":7, "enabled":True}
    system.save_settings(params)
    monkeypatch.setattr(system, "discover", lambda *args, **kwargs: ([], {"etag":"test"}, 304))
    system.run_due()
    assert system.get_source("C01")["etag"] == "test"
    assert system.run("C01", trigger="scheduled")["status"] == "busy"
    def fails(*args, **kwargs):
        raise OSError("temporary error")
    monkeypatch.setattr(system, "discover", fails)
    assert system.run("C01")["status"] == "error"
    restarted = SourceSystem(system.repo, root=system.root)
    restarted.setup()
    assert restarted.get_source("C01")["failure_count"] == 1
    restarted.save_settings(params | {"enabled":False})
    assert restarted.get_source("C01")["next_at"] == ""


def test_feed_metadata_is_not_body():
    record = feed_items(b"<rss><channel><item><title>Title</title><link>/item</link><description>An abstract.</description><pubDate>Mon, 14 Dec 2026 10:30:00 GMT</pubDate></item></channel></rss>", "https://example.com/feed")[0]
    assert (record.kind, record.url, record.published_at) == ("metadata", "https://example.com/item", "2026-12-14")


def test_feed_to_review_to_new_version(system, monkeypatch):
    feed = b'<rss><channel><item><title>Productivity research</title><link>https://openai.com/index/study</link></item></channel></rss>'
    original = 'The study estimated productivity by recording the time needed to complete comparable tasks. '
    variant = ['It included both eligible treatment workers and an independent comparison group.']

    def response(client, url, hosts, **opts):
        if url.endswith('/feed'):
            return url, {"Content-Type":"application/rss+xml"}, feed, 200
        text = original + variant[0] + ' Results varied with task characteristics and the design of the workflow.'
        method = 'The researchers compared the same workflow across multiple teams, independently recorded incomplete outcomes, and reported changes in the criteria used to determine whether a task met the final standard.'
        body = ('<html><main><h1>Productivity research</h1><p>' + text + '</p><p>' + method + '</p></main></html>').encode()
        return url, {"Content-Type":"text/html"}, body, 200

    monkeypatch.setattr(system.reader, "request", response)
    system.save_settings({"source_id":"C01", "name":"Test publisher", "source_type":"rss",
                          "url_or_query":"https://openai.com/feed", "tier":1, "track_ids":["ai"],
                          "cron_expr":"0 9 * * *", "daily_cap":20, "enabled":False})
    assert system.run("C01")["added"] == 1
    assert system.run("C01")["duplicates"] == 1
    variant[0] = 'A correction changed the definition of the endpoint in the analysis group.'
    assert system.run("C01")["added"] == 1
    results = system.documents(q="Productivity research")
    assert results["total"] == 2
    assert {row["version"] for row in results["items"]} == {1,2}
    assert all(row["work_id"] == results["items"][0]["work_id"] for row in results["items"])
    assert len(system.reviews()) == 2


def test_topic_coverage_counts_works_and_flags_revised_support(system):
    url="https://metr.org/research/example"
    quote="一项对照实验测量生产率，样本包含相同任务、两种运行条件和全部返工记录。"
    body=quote + "研究员按照任务开始时间和结果验收时间记录生产率，保留验证失败和重复运行的观察。"*3
    args={"source_id":"D01","title":"生产率对照实验","url":url,"published_at":"2026-11-15","level":"body","topic":6}
    first=system.add_manual_material(**args,text=body)
    assert not first["duplicate"]
    assert system.add_manual_material(**args,text=body)["duplicate"]
    rid=system.document(first["version_id"])["review"]["id"]
    system.save_draft(rid,{"question":"流程调整能节省多少时间？","claim":"该样本记录了返工","argument":"同任务对照",
                            "mechanism":"验收以任务为单位","preconditions":"两组一样的验收标准","invalidation":"漏记失败",
                            "quote":quote,"topic":6,"relation_type":"Validates","scope":"仅限当前任务样本"})
    system.review(rid,"approve")
    revised=system.add_manual_material(**args,text=body+"后续修订补充了验收失败的分母。")
    assert system.documents(topic=6,role="research")["total"]==2
    assert system.documents(topic=6,role="statistics")["total"]==0
    coverage=system.coverage()
    row=coverage["topics"][5]
    assert row["coverage"]["research"]["body"]==1
    assert row["approved"]["Validates"]==1
    assert coverage["impact"][0]["version_id"]==revised["version_id"]
    diff=system.compare_versions(revised["version_id"])
    assert any("后续修订" in line for line in diff["lines"])
    assert diff["affected"][0]["claim"]=="该样本记录了返工"


def test_manual_metadata_never_starts_review(system):
    payload=system.add_manual_material(source_id="P09",title="公开采购线索",url="https://www.usaspending.gov/award/example",
                                       text="采购记录：待核履约情况。",published_at=None,level="metadata",topic=4)
    item=system.document(payload["version_id"])
    assert item["review"] is None
    assert item["details"]["reviewer_topics"]==[4]
    assert system.coverage()["topics"][3]["coverage"]["buyer"]=={"body":0,"lead":1}
    system.review_topics(payload["version_id"],[7,10])
    updated=system.document(payload["version_id"])
    assert updated["details"]["initial_topics"]==[4]
    assert updated["details"]["classification"]=="人工确认"
    assert system.documents(topic=4,role="buyer")["total"]==0
    assert system.documents(topic=7,role="buyer")["total"]==1
    with system.repo.connect() as con:
        assert con.execute("SELECT previous,current FROM source_topic_edits").fetchone()[:]==("[4]","[7,10]")


def test_duplicate_detection_stays_available_after_daily_cap(system,monkeypatch):
    sid="C01"
    url="https://openai.com/index/example"
    text=["Comparable workflows and a matched comparison sample. "*9]
    monkeypatch.setattr(system,"discover",lambda *args,**kwargs:(
        [Material("Productivity measurement",url,text[0],"body")],{},200))
    system.save_settings({"source_id":sid,"name":"Public evidence","source_type":"url",
                          "url_or_query":url,"tier":1,"track_ids":["ai"],"cron_expr":"0 9 * * *",
                          "daily_cap":1,"enabled":False})
    assert system.run(sid)["added"]==1
    checked=system.run(sid)
    assert checked["status"]=="ok" and checked["duplicates"]==1 and checked["added"]==0
    text[0]+="A revision clarified what counts as a completed task."
    deferred=system.run(sid)
    assert deferred["status"]=="partial" and deferred["added"]==0
    assert system.documents(q="Productivity measurement")["total"]==1
