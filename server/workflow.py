"""Event-driven task graph. Only the active revision can commit work."""

import asyncio
from urllib.parse import urlsplit

from .base import ask, load, save, ModelError
from .planning import (
    rank_sources,
    budget_lines,
    calculate,
    change_summary,
    plan_schedule,
)
from .research import discovery, inspect_page, now, open_browser

JOBS = {}
ROLES = ("lead", "venue", "supply", "plan", "finance", "audit")


def version(brief, n, old=None):
    changes = change_summary(old["brief"], brief) if old else []
    return dict(
        revision=n,
        brief=brief,
        sources=[],
        tasks={r: "waiting" for r in ROLES},
        events=[],
        venues=[],
        lines=[],
        balance=None,
        schedule=[],
        issues=[],
        changes=changes,
        summary="",
        status="running",
        created=now(),
    )


def update(sid, n, role, text, state="running", **values):
    run = load(sid)
    if run["revision"] != n or run["status"] not in ("running", "paused"):
        raise asyncio.CancelledError
    v = run["versions"][-1]
    v.update(values)
    v["tasks"][role] = state
    run["seq"] += 1
    v["events"].append(
        dict(seq=run["seq"], time=now(), role=role, text=text, state=state)
    )
    if v["status"] in ("complete", "partial", "failed", "stopped"):
        run["status"] = v["status"]
    save(run)


async def ready(sid, n):
    while True:
        run = load(sid)
        if run["revision"] != n or run["status"] not in ("running", "paused"):
            raise asyncio.CancelledError
        if run["status"] == "running":
            return run["versions"][-1]
        await asyncio.sleep(0.28)


async def get_sources(sid, n, spec, role, browser, previous):
    async def log(msg, state="running", **kw):
        await ready(sid, n)
        update(sid, n, role, msg, state, **kw)

    copied = []
    if previous and all(spec[k] == previous["brief"][k] for k in ("city", "date")):
        copied = [s for s in previous["sources"] if s["role"] == role]
    if copied:
        current = await ready(sid, n)
        sources = current["sources"] + copied
        await log(
            f"沿用上一版 {len(copied)} 页原始证据，按新约束复核",
            "done",
            sources=sources,
            venues=rank_sources(sources, spec),
        )
        return

    phrase = (
        "会议空间 酒店 活动场地 剧院式 容量"
        if role == "venue"
        else "发布会 茶歇 人均 会议跟拍 设备租赁 报价"
    )
    query = f"{spec['city']} {phrase}"
    try:
        answer = await ask(
            "你是公开网页调研员。根据类别、城市与约束，返回适用于搜索引擎的单句中文 query。禁止输出 URL、报价或事实。",
            {"类别": phrase, "需求": spec},
            limit=110,
            timeout=8,
        )
        q = answer.get("query", "")
        if isinstance(q, str) and spec["city"] in q and len(q) <= 90:
            query = q
    except ModelError:
        pass
    await log("公开检索 · " + query)
    urls = await discovery(spec["city"], role, query)
    gate = asyncio.Semaphore(3)

    async def job(url):
        async with gate:
            await log("打开 " + urlsplit(url).netloc)
            try:
                source = await inspect_page(url, spec, role, browser)
            except Exception as err:
                code = getattr(getattr(err, "response", None), "status_code", None)
                reason = (
                    f"HTTP {code}"
                    if code
                    else (
                        str(err)
                        if type(err) is ValueError and len(str(err)) < 30
                        else "页面不可用或未通过核验"
                    )
                )
                await log(urlsplit(url).netloc + " · " + reason)
                return
            current = await ready(sid, n)
            if any(s["url"] == source["url"] for s in current["sources"]):
                return
            sources = [*current["sources"], source]
            kind = "已截取浏览器原文" if source["shot"] else "已提取网页文本"
            await log(
                f"{kind} · {source['title'][:32]}",
                sources=sources,
                venues=rank_sources(sources, spec),
            )

    await asyncio.gather(*(job(u) for u in urls))
    current = await ready(sid, n)
    count = sum(s["role"] == role for s in current["sources"])
    await log(
        f"完成核验 · {count} 个有效来源" if count else "无可核实来源，列入待询",
        "done" if count else "warning",
    )


async def arrange(sid, n, spec):
    await ready(sid, n)
    update(sid, n, "plan", "编排进场、发布、样机交接和撤场")
    items, mode = await plan_schedule(spec)
    await ready(sid, n)
    update(
        sid,
        n,
        "plan",
        ("模型编排" if mode == "model" else "基础流程模板") + f" · {len(items)} 个节点",
        "done",
        schedule=items,
    )


async def execute(sid, n, refresh=False):
    driver = browser = None
    try:
        initial = load(sid)
        spec = initial["versions"][-1]["brief"]
        previous = initial["versions"][-2] if n > 1 and not refresh else None
        update(sid, n, "lead", "已确认约束，分派场地、采购与策划任务")
        if (
            not previous
            or not previous["sources"]
            or any(previous["brief"][k] != spec[k] for k in ("city", "date"))
        ):
            driver, browser = await open_browser()
            update(
                sid,
                n,
                "lead",
                "已启动隔离浏览器" if browser else "浏览器不可用，将显示网页原文摘录",
            )
        async with asyncio.timeout(120):
            async with asyncio.TaskGroup() as group:
                for role in ("venue", "supply"):
                    group.create_task(
                        get_sources(sid, n, spec, role, browser, previous)
                    )
                group.create_task(arrange(sid, n, spec))
        v = await ready(sid, n)
        venues = rank_sources(v["sources"], spec)
        lines = budget_lines(v["sources"], spec)
        balance = calculate(lines, spec["budget"])
        update(
            sid,
            n,
            "finance",
            f"核算 {len(lines)} 个费用科目 · {balance['state']}",
            "done",
            lines=lines,
            balance=balance,
            venues=venues,
        )
        update(sid, n, "audit", "交叉检查人数、档期、报价口径与必需服务")
        issues = []
        matched = [x for x in venues if x["status"] == "容量已核"]
        if not matched:
            issues.append("已查范围内无已核实容量的可选场地，请补查其他会场。")
        if balance["excess"]:
            issues.append(
                f"按选定服务的公开参考价至少超出预算 {balance['excess'] / 100:,.2f} 元，请复核服务标准或另行询价。"
            )
        if balance["missing"]:
            issues.append("缺少可比报价：" + "、".join(balance["missing"]) + "。")
        if balance["floor"]:
            issues.append("参考价或起价仅用于初筛，需核对税费与最低消费。")
        issues.append("档期、进撤场时间及设备包含项需向场地方确认。")
        payload = {
            "任务": spec,
            "候选": [
                {k: x[k] for k in ("hotel", "room", "capacity", "status")}
                for x in venues
            ],
            "风险": issues,
            "已知费用元": balance["known"] / 100,
            "版本变化": v["changes"],
        }
        try:
            answer = await ask(
                "你是审核负责人，从容量已核且未被排除的候选中选一个值得优先询价的酒店。"
                "只返回 JSON 字段 hotel 原样复制全称，无合适则为空串；priority 是 budget、date、equipment 三选一。"
                "偏好是待验证要求，不能当成事实。",
                payload,
                limit=180,
            )
            selected = next(
                (x for x in matched if x["hotel"] == answer.get("hotel")), None
            )
            priorities = {
                "budget": "请先索取含税分项报价与最低消费口径。",
                "date": "请先确认档期、搭建时段和撤场限制。",
                "equipment": "请先确认场租包含的音视频设备，避免重复采购。",
            }
            if selected:
                suggestion = f"建议先询价{selected['hotel']}的{selected['room']}，网页列出的剧院式容量为 {selected['capacity']} 人。"
                suggestion += priorities.get(
                    answer.get("priority")
                    if isinstance(answer.get("priority"), str)
                    else "",
                    priorities["budget"],
                )
            elif not matched:
                suggestion = (
                    "当前没有符合人数且已核实容量的候选，建议扩大场地调研范围。"
                )
            else:
                raise ModelError("候选冲突")
            audit = "模型建议与候选证据已核对"
        except ModelError:
            suggestion = (
                "优先核对可用场地的书面报价、税费和档期，再决定是否预订。"
                if matched
                else "需补充符合人数要求的场地证据，暂缓选定会场。"
            )
            audit = "模型建议不可用，已完成规则审核"
        if spec["preference"]:
            suggestion += f"偏好「{spec['preference']}」仍需单独确认。"
        await ready(sid, n)
        update(sid, n, "audit", audit, "done", issues=issues, summary=suggestion)
        partial = not matched or balance["missing"] or balance["floor"]
        update(
            sid,
            n,
            "lead",
            "初选完成 · 仍有待核事项" if partial else "已生成策划方案",
            "done",
            status="partial" if partial else "complete",
        )
    except asyncio.CancelledError:
        return
    except Exception as err:
        update(
            sid,
            n,
            "lead",
            "本轮超时，保留已采集资料"
            if isinstance(err, TimeoutError)
            else "有任务未完成，可重试或导出部分结果",
            "warning",
            status="failed",
        )
    finally:
        if browser:
            await browser.close()
        if driver:
            await driver.stop()


def launch(run, brief, refresh=False):
    sid = run["id"]
    old = run["versions"][-1] if run["versions"] else None
    if sid in JOBS:
        JOBS[sid].cancel()
    if old and old["status"] in ("running", "paused"):
        old["status"] = "stopped"
    run["revision"] += 1
    n = run["revision"]
    run["versions"].append(version(brief, n, old))
    run["status"] = "running"
    run["seq"] += 1
    save(run)
    task = asyncio.create_task(execute(sid, n, refresh))
    JOBS[sid] = task
    task.add_done_callback(
        lambda t: JOBS.pop(sid, None) if JOBS.get(sid) == t else None
    )
    return run
