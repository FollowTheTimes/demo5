from io import BytesIO
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from .planning import budget_lines, calculate


def sheet(book, name, headings, rows):
    table = book.create_sheet(name)
    table.append(headings)
    for row in rows:
        table.append(row)
        for cell in table[table.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"
    for cell in table[1]:
        cell.fill = PatternFill("solid", fgColor="15343F")
        cell.font = Font(color="DAFFF3", bold=True)
    for i in range(1, len(headings) + 1):
        table.column_dimensions[get_column_letter(i)].width = min(
            62,
            max(
                15,
                max(len(str(c.value or "")) * 1.7 for c in table[get_column_letter(i)])
                + 4,
            ),
        )
    for row in table:
        for cell in row:
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        table.row_dimensions[row[0].row].height = 31
    table.freeze_panes = "A2"
    return table


def document(v, kind):
    spec = v["brief"]
    lines = v["lines"] or budget_lines(v["sources"], spec)
    balance = calculate(lines, spec["budget"])
    version = f"v{v['revision']}"
    state = {"complete": "已完成", "partial": "初选 · 待核实"}.get(
        v["status"], "未完成"
    )
    info = f"{version} · {state} · {v['created']}"
    sources = [[s["id"], s["title"], s["url"], s["time"]] for s in v["sources"]]
    buffer = BytesIO()
    if kind == "plan":
        doc = Document()
        normal = doc.styles["Normal"]
        normal.font.name = "Microsoft YaHei"
        normal._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
        normal.font.size = Pt(10.5)
        doc.add_heading(spec["subject"], 0)
        doc.add_paragraph(info)
        doc.add_paragraph(
            f"{spec['city']}  /  {spec['guests']} 人  /  预算 ¥{spec['budget']:,}  /  {spec['date']}  /  {spec['hours']}"
        )
        doc.add_heading("初选与建议", level=1)
        doc.add_paragraph(v["summary"] or "尚在核验，请勿据此确认档期与金额。")
        doc.add_paragraph(
            f"已知参考成本 ¥{balance['known'] / 100:,.2f} · {balance['state']}。未报价项不计作免费。"
        )
        for item in v["issues"] or balance["missing"]:
            doc.add_paragraph(item, style="List Bullet")
        for heading, rows in [
            (
                "场地候选",
                [
                    [
                        x["hotel"],
                        x["room"],
                        f"剧院 {x['capacity'] or '待核'}",
                        x["status"],
                        x["source"],
                    ]
                    for x in v["venues"]
                ],
            ),
            ("执行流程", v["schedule"]),
            ("版本变更", [[x] for x in v["changes"]]),
            ("来源与采集时间", sources),
        ]:
            doc.add_heading(heading, level=1)
            for row in rows:
                doc.add_paragraph("   ·   ".join(map(str, row)))
            if not rows:
                doc.add_paragraph("暂无记录")
        doc.save(buffer)
    else:
        book = Workbook()
        book.remove(book.active)
        if kind == "budget":
            overview = sheet(
                book,
                "预算总览",
                ["项目", "数值或状态"],
                [
                    ["版本", info],
                    ["预算上限（元）", spec["budget"]],
                    ["已知金额（元）", 0],
                    ["测算口径", balance["state"]],
                    ["待询价", "、".join(balance["missing"]) or "无"],
                    ["备注", "不含未知费用。起价仅代表下界，需确认税费和档期。"],
                ],
            )
            rows = [
                [
                    l["kind"],
                    l["unit"],
                    l["qty"],
                    None if l["price"] is None else l["price"] / 100,
                    None,
                    "待询"
                    if l["price"] is None
                    else ("参考下界" if l.get("lower") else "已报价"),
                    l.get("source"),
                    l.get("quote"),
                ]
                for l in lines
            ]
            detail = sheet(
                book,
                "明细",
                [
                    "项目",
                    "单位",
                    "数量",
                    "单价（元）",
                    "小计（元）",
                    "口径",
                    "来源",
                    "原文",
                ],
                rows,
            )
            for i, l in enumerate(lines, 2):
                if l["price"] is not None:
                    detail[f"E{i}"] = f"=ROUND(C{i}*D{i},2)"
            overview["B4"] = f"=SUM('明细'!E2:E{len(lines) + 1})"
            sheet(
                book,
                "候选对比",
                ["酒店", "厅名", "剧院容量", "核验结果", "来源"],
                [
                    [x["hotel"], x["room"], x["capacity"], x["status"], x["source"]]
                    for x in v["venues"]
                ],
            )
        else:
            rows = [
                ["筹备期", "确认场地、档期、报价和税费", "采购", "书面报价", "待确认"],
                ["会前", "准备展台、P-07 样机和备用物料", "场务", "场地确认", "待执行"],
            ]
            for time, task, owner in v["schedule"]:
                rows.append([time, task, owner, rows[-1][1], "待执行"])
            for missing in balance["missing"]:
                rows.append(
                    [
                        "询价",
                        f"补齐{missing}的含税服务报价",
                        "采购",
                        "核对包含项",
                        "待询",
                    ]
                )
            sheet(
                book, "执行清单", ["时间", "事项", "责任人", "前置条件", "状态"], rows
            )
            sheet(
                book,
                "版本",
                ["记录", "说明"],
                [["本次快照", info], ["主题", spec["subject"]]],
            )
        index = sheet(book, "来源索引", ["编号", "页面", "网址", "采集时间"], sources)
        for row in range(2, len(sources) + 2):
            cell = index.cell(row, 3)
            cell.hyperlink = cell.value
            cell.style = "Hyperlink"
        book.save(buffer)
    return buffer.getvalue()
