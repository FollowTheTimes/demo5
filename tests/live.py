"""Explicit, paid live integration test. Requires a running server, API key and internet."""

from io import BytesIO
import os
import time
import httpx
from openpyxl import load_workbook
from docx import Document

url = os.getenv("APP_URL", "http://127.0.0.1:8765") + "/api/"
with httpx.Client(base_url=url, timeout=90, trust_env=False) as client:

    def post(path, **data):
        return client.post(path, json=data).raise_for_status().json()

    def finish(sid):
        start = time.monotonic()
        while time.monotonic() - start < 145:
            r = client.get("runs/" + sid).raise_for_status().json()
            if r["status"] not in ("running", "paused"):
                v = r["versions"][-1]
                print(
                    "revision",
                    v["revision"],
                    v["status"],
                    "sources",
                    len(v["sources"]),
                    "shots",
                    sum(bool(s["shot"]) for s in v["sources"]),
                    "amount",
                    v["balance"],
                    "agenda",
                    len(v["schedule"]),
                    "seconds",
                    round(time.monotonic() - start, 1),
                )
                print(
                    "results",
                    [(x["hotel"], x["capacity"], x["status"]) for x in v["venues"]],
                )
                print(
                    "agent events",
                    [
                        e["text"]
                        for e in v["events"]
                        if e["state"] in ("warning", "done")
                    ],
                )
                assert v["status"] in ("partial", "complete")
                return v
            time.sleep(0.6)
        raise TimeoutError("Task did not finish")

    a = post(
        "interpret",
        text="在上海筹备一场弦光 ONE 新品发布会，200人，预算5万元，优先江景，日期待定。",
    )
    print("planner", a)
    assert (
        a["mode"] == "model"
        and a["brief"]["guests"] == 200
        and a["brief"]["budget"] == 50000
    )
    sid = post("runs", **a["brief"])["id"]
    path = "runs/" + sid
    cmd = path + "/commands"
    assert post(cmd, action="pause", revision=1)["status"] == "paused"
    assert post(cmd, action="resume", revision=1)["status"] == "running"
    one = finish(sid)
    assert one["venues"] and any(s["shot"] for s in one["sources"])
    b = post("interpret", text="改成300人，3万元预算，第一家不要了。", id=sid)
    print("replan", b)
    assert (
        b["mode"] == "model"
        and b["brief"]["guests"] == 300
        and b["brief"]["budget"] == 30000
    )
    post(cmd, action="revise", revision=1, brief=b["brief"])
    two = finish(sid)
    assert any(
        x["status"] == "已排除" and x["hotel"] == one["venues"][0]["hotel"]
        for x in two["venues"]
    )
    assert client.get(path).json()["versions"][0]["balance"] == one["balance"]
    assert two["balance"]["known"] == sum(x["subtotal"] or 0 for x in two["lines"])
    for kind in ("plan", "budget", "checklist"):
        file = client.get(f"{path}/versions/2/exports/{kind}").raise_for_status()
        data = BytesIO(file.content)
        if kind == "plan":
            assert "v2" in Document(data).paragraphs[1].text
        else:
            wb = load_workbook(data)
            assert len(wb.sheetnames) >= 3
            if kind == "budget":
                assert wb["预算总览"]["B4"].data_type == "f"
                assert wb["明细"]["C3"].value == 300
            wb.close()
        print("validated", kind, len(file.content))
