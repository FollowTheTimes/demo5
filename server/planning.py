import re
from pydantic import BaseModel, Field, ValidationError
from .base import ask, ModelError


class Brief(BaseModel):
    city: str = Field(
        default="上海",
        min_length=1,
        max_length=18,
        pattern=r"^[\u4e00-\u9fffA-Za-z ]+$",
    )
    guests: int = Field(default=200, ge=1, le=100000)
    budget: int = Field(default=50000, ge=1, le=100000000)
    date: str = Field(default="日期待定", max_length=35)
    preference: str = Field(default="优先江景", max_length=100)
    excluded: list[str] = Field(default_factory=list, max_length=30)
    hours: str = Field(default="18:00–22:00", max_length=35)
    subject: str = Field(default="弦光 ONE 新品发布会", min_length=1, max_length=80)


async def interpret(text, previous, venues):
    baseline = previous or Brief().model_dump()
    prompt = """你是发布会总指挥，解析用户的中文要求为 JSON：city 城市去掉末尾市；guests 正整数；budget 整数元，万元要换算；
date 日期或日期待定；hours 活动含进撤场时段；subject 活动名称；preference 软偏好；excluded 被排除的酒店名称数组。
除用户明确变更的字段以外，原条件必须保持不动。禁止自行推测日期、数字、供应商。只允许排除当前候选或用户点名的酒店。
'第一家'指候选数组第0项。只返回键值对，不带解释。"""
    mode = "model"
    try:
        answer = await ask(
            prompt, {"当前条件": baseline, "候选": venues, "指令": text}, limit=420
        )
        new = Brief.model_validate(
            {
                **baseline,
                **{k: v for k, v in answer.items() if k in baseline and v is not None},
            }
        ).model_dump()
    except (ModelError, ValidationError):
        mode, new = "rules", dict(baseline)
        city = re.search(r"(上海|北京|深圳|广州|杭州|苏州|南京|成都|西安|厦门)", text)
        if city:
            new["city"] = city[1]
    if match := re.search(r"(\d{1,6})\s*(?:人|位|名)", text):
        new["guests"] = int(match[1])
    if match := re.search(r"(\d+(?:\.\d+)?)\s*(万元?|元|块钱)", text.replace(",", "")):
        new["budget"] = int(float(match[1]) * (10000 if "万" in match[2] else 1))
    if (
        venues
        and re.search(r"第一[个家名]|首选", text)
        and re.search("不用|不能|不要|排除|去掉|禁用|不选|换掉", text)
    ):
        new["excluded"] = list(dict.fromkeys([*baseline["excluded"], venues[0]]))
    if previous and not re.search("解除|清空|恢复|取消排除", text):
        new["excluded"] = list(dict.fromkeys([*baseline["excluded"], *new["excluded"]]))
    return {"brief": Brief.model_validate(new).model_dump(), "mode": mode}


def rank_sources(sources, brief):
    venues = []
    for src in sources:
        if not src["rooms"]:
            continue
        hotel = src["title"].split("|")[-1].strip()

        def ordering(room):
            seats = room["capacity"]
            return (
                seats is None or seats < brief["guests"],
                abs((seats or 0) - brief["guests"]),
            )

        best = min(src["rooms"], key=ordering)
        cap = best["capacity"]
        status = "容量已核"
        if any(x.strip() and x.strip() in hotel for x in brief["excluded"]):
            status = "已排除"
        elif cap is None:
            status = "容量待核"
        elif cap < brief["guests"]:
            status = "席位不足"
        venues.append({**best, "hotel": hotel, "status": status, "source": src["id"]})
    return sorted(
        venues,
        key=lambda v: (
            ["容量已核", "容量待核", "席位不足", "已排除"].index(v["status"]),
            abs((v["capacity"] or 0) - brief["guests"]),
            v["hotel"],
        ),
    )


def budget_lines(sources, brief):
    lines = []
    for label in ("场地租赁", "餐饮茶歇", "活动摄影", "音视频设备", "现场人员"):
        offers = [
            dict(offer, source=s["id"])
            for s in sources
            for offer in s["offers"]
            if offer["kind"] == label
        ]
        choices = []
        for offer in offers:
            quantity = brief["guests"] if offer["unit"] == "人" else 1
            if quantity < offer["minimum"]:
                continue
            if offer["unit"] == "半天":
                times = re.findall(r"(\d{1,2}):(\d{2})", brief["hours"])
                if len(times) != 2:
                    continue
                start, end = (int(h) * 60 + int(m) for h, m in times)
                if not 0 < end - start <= 240:
                    continue
            choices.append(
                {**offer, "qty": quantity, "subtotal": offer["price"] * quantity}
            )
        if choices:
            lines.append(min(choices, key=lambda x: x["subtotal"]))
        else:
            lines.append(
                {
                    "kind": label,
                    "price": None,
                    "unit": "待询",
                    "subtotal": None,
                    "qty": None,
                    "source": None,
                }
            )
    return lines


def calculate(lines, budget_yuan):
    known = sum(l["subtotal"] for l in lines if l["subtotal"] is not None)
    missing = [l["kind"] for l in lines if l["subtotal"] is None]
    floor = any(l.get("lower") for l in lines)
    excess = max(0, known - 100 * budget_yuan)
    state = (
        "所选报价下界超支"
        if excess
        else "仍需询价"
        if missing or floor
        else "公开报价在预算内"
    )
    return {
        "known": known,
        "excess": excess,
        "missing": missing,
        "floor": floor,
        "state": state,
    }


def change_summary(old, new):
    changes = []
    for field, name in {
        "city": "城市",
        "guests": "人数",
        "budget": "预算",
        "date": "日期",
        "hours": "时段",
        "preference": "偏好",
        "excluded": "排除场地",
        "subject": "主题",
    }.items():
        if old[field] != new[field]:
            changes.append(f"{name}  {old[field] or '无'} → {new[field] or '无'}")
    return changes


async def plan_schedule(brief):
    fallback = [
        ["18:00", "进场布置 · 样机点验", "舞台监督"],
        ["18:30", "灯光、音频与讲解彩排", "技术组"],
        ["19:00", "签到开场 · 产品亮相", "主持人"],
        ["19:30", "拆解演示 · 降噪体验", "产品团队"],
        ["20:10", "媒体提问与体验", "公关组"],
        ["20:40", "P-07 样机签收交接", "舞台监督"],
        ["21:00", "清场与撤台", "场务"],
    ]
    try:
        reply = await ask(
            "你是现场策划。按给定人数、日期与时段生成6到8个简洁流程节点，包含进场、彩排、产品演示、观众提问、样机交还与撤场。夜间活动在时段内时必须包含20:40交还P-07。不得虚构场地和价格。返回JSON字段 items，每行均为[HH:MM,不超过24字的事项,角色]的数组。",
            brief,
            limit=520,
        )
        rows = reply.get("items")
        if (
            isinstance(rows, list)
            and 4 <= len(rows) <= 10
            and all(
                isinstance(r, list)
                and len(r) == 3
                and all(isinstance(x, str) and 0 < len(x) < 70 for x in r)
                and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", r[0])
                for r in rows
            )
        ):
            return sorted(rows), "model"
    except ModelError:
        pass
    if brief["hours"] != "18:00–22:00":
        fallback = [["时间待排", i[1], i[2]] for i in fallback]
    return fallback, "rules"
