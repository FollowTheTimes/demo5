import asyncio
import pytest
from bs4 import BeautifulSoup
from server import planning
from server.planning import Brief, rank_sources, calculate, budget_lines
from server.research import parse_rooms, service_quotes, check_url
from server.base import ModelError


def test_header_and_empty_cells():
    html = "<table><tr><td></td><td>接待</td><td>剧院</td><td>宴会</td></tr><tr><td>东厅</td><td></td><td>210</td><td>150</td></tr></table>"
    assert parse_rooms(BeautifulSoup(html, "html.parser"))[0]["capacity"] == 210


def test_unknown_and_insufficient_distinct():
    src = {
        "title": "上海 | 甲酒店",
        "id": "1",
        "rooms": [{"room": "大会议室", "capacity": 199}],
    }
    assert rank_sources([src], Brief().model_dump())[0]["status"] == "席位不足"
    src["rooms"][0]["capacity"] = None
    assert rank_sources([src], Brief().model_dump())[0]["status"] == "容量待核"
    assert (
        rank_sources([src], Brief(excluded=["甲酒店"]).model_dump())[0]["status"]
        == "已排除"
    )


@pytest.mark.parametrize(
    "n,b,total,excess",
    [(200, 50000, 25000, 0), (300, 30000, 28000, 0), (300, 25000, 28000, 3000)],
)
def test_exact_budget(n, b, total, excess):
    lines = [
        {"subtotal": x * 100, "kind": "已报价"}
        for x in (9000, 5500, 2500, 2000, n * 30)
    ]
    answer = calculate(lines, b)
    assert (answer["known"], answer["excess"]) == (total * 100, excess * 100)
    lines[-1] = {"subtotal": None, "kind": "餐饮"}
    assert calculate(lines, b)["known"] == 1900000
    assert calculate(lines, b)["state"] == "仍需询价"


def test_real_unit_and_minimum():
    offers = service_quotes("基础茶歇套餐 最低20人起 · ¥120/人起，包含四道菜")
    sources = [{"id": "s", "offers": offers}]
    assert budget_lines(sources, Brief(guests=10).model_dump())[1]["subtotal"] is None
    assert budget_lines(sources, Brief(guests=20).model_dump())[1]["subtotal"] == 240000
    assert not service_quotes("电话 13800138000 会场有 1200 人")


@pytest.mark.parametrize(
    "url",
    ["http://127.0.0.1/test", "http://[::1]/", "file:///local", "http://10.0.0.1/"],
)
def test_private_pages_are_rejected(url):
    with pytest.raises(ValueError):
        asyncio.run(check_url(url))


def test_interpret_fallback(monkeypatch):
    async def fail(*args, **kwargs):
        raise ModelError("不可用")

    monkeypatch.setattr(planning, "ask", fail)
    data = asyncio.run(
        planning.interpret(
            "改成300人3万元，排除第一家", Brief().model_dump(), ["甲酒店"]
        )
    )
    assert data["brief"]["budget"] == 30000
    assert data["brief"]["guests"] == 300 and data["brief"]["excluded"] == ["甲酒店"]
    assert data["mode"] == "rules"
