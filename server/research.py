"""Source discovery, public-only retrieval and extractive evidence for the live demo."""

import asyncio
import base64
from datetime import datetime
import ipaddress
import re
import socket
from urllib.parse import parse_qs, urljoin, urlsplit

from bs4 import BeautifulSoup
import httpx
from playwright.async_api import async_playwright

from .base import DATA, new_id

# Discovery seeds are real URLs, never fees, venue records or stored search results.
HOTELS = {
    "上海": (
        "shanghai",
        [
            "pudongshangrila",
            "jinganshangrila",
            "kerryhotelpudong",
            "shangrilahongqiaoairport",
        ],
    ),
    "北京": ("beijing", ["chinaworld", "shangrila", "kerryhotel"]),
    "深圳": ("shenzhen", ["futianshangrila", "shangrila"]),
    "广州": ("guangzhou", ["shangrila"]),
    "杭州": ("hangzhou", ["midtownshangrila", "shangrila"]),
    "成都": ("chengdu", ["shangrila"]),
    "南京": ("nanjing", ["shangrila"]),
    "苏州": ("suzhou", ["shangrila"]),
    "西安": ("xian", ["shangrila"]),
    "厦门": ("xiamen", ["shangrila"]),
}
SHANGHAI_SERVICES = [
    "https://ausbery.com/tea-coffee-break-menu-sample/",
    "https://bjdsby.com/shanghai/",
]
AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"
SHOTS = DATA / "evidence"
SHOTS.mkdir(exist_ok=True)


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


async def check_url(url):
    parsed = urlsplit(url)
    if (
        parsed.scheme not in ("https", "http")
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.port not in (None, 80, 443)
        or "\\" in url
    ):
        raise ValueError("仅接受公开网页")
    addrs = await asyncio.get_running_loop().getaddrinfo(
        parsed.hostname, None, type=socket.SOCK_STREAM
    )
    # Some local proxies resolve all sites to the RFC 2544 benchmark network.
    # Keep that exception confined to fixed HTTPS entry points, with TLS verification.
    seed = parsed.scheme == "https" and parsed.hostname in {
        "www.bing.com",
        "www.shangri-la.com",
        "ausbery.com",
        "bjdsby.com",
        "www.bjdsby.com",
    }

    def public(ip):
        return ip.is_global or (seed and ip in ipaddress.ip_network("198.18.0.0/15"))

    if not addrs or not all(
        public(ipaddress.ip_address(item[-1][0])) for item in addrs
    ):
        raise ValueError("无法确认公开地址")


async def fetch(url):
    async with (
        asyncio.timeout(15),
        httpx.AsyncClient(
            headers={"User-Agent": AGENT, "Accept-Language": "zh-CN,zh;q=0.9"},
            timeout=10,
        ) as client,
    ):
        for _ in range(4):
            await check_url(url)
            async with client.stream("GET", url) as response:
                if response.is_redirect:
                    url = urljoin(url, response.headers["location"])
                    continue
                response.raise_for_status()
                if "html" not in response.headers.get("content-type", ""):
                    raise ValueError("非 HTML 页面")
                data = bytearray()
                async for block in response.aiter_bytes():
                    data.extend(block)
                    if len(data) > 5_000_000:
                        raise ValueError("网页过大")
                return str(response.url), data.decode(
                    response.encoding or "utf-8", errors="replace"
                )
    raise ValueError("页面多次跳转")


async def discovery(city, role, query):
    seeds = []
    if role == "venue" and city in HOTELS:
        slug, hotels = HOTELS[city]
        seeds = [
            f"https://www.shangri-la.com/cn/{slug}/{hotel}/meetings-events/event-spaces/"
            for hotel in hotels
        ]
    if role == "supply" and city == "上海":
        seeds = list(SHANGHAI_SERVICES)
    found = []
    try:
        _, html = await fetch(
            str(httpx.URL("https://www.bing.com/search", params={"q": query}))
        )
        for link in BeautifulSoup(html, "html.parser").select("li.b_algo h2 a[href]"):
            url = link["href"]
            p = urlsplit(url)
            if p.hostname and p.hostname.endswith(".bing.com"):
                encoded = parse_qs(p.query).get("u", [""])[0]
                if not encoded.startswith("a1"):
                    continue
                url = base64.urlsafe_b64decode(encoded[2:] + "===").decode()
            if url.startswith("https://") and url not in found + seeds:
                found.append(url)
    except (httpx.HTTPError, OSError, KeyError, ValueError):
        pass
    return seeds + found[: (2 if seeds else 5)]


def parse_rooms(soup):
    """Use the named column, keeping blank cells so reception is never counted as theatre."""
    rooms = []
    for table in soup.select("table"):
        idx = None
        for tr in table.select("tr"):
            cells = [" ".join(c.stripped_strings).strip() for c in tr.select("th,td")]
            headings = [
                i
                for i, c in enumerate(cells)
                if c in ("剧院", "剧院式", "剧场式", "剧院型", "Theatre", "Theater")
            ]
            if headings:
                idx = headings[0]
                continue
            if idx is None or len(cells) <= idx or not cells[0]:
                continue
            value = cells[idx].replace(",", "")
            if value.isdigit() and 0 < int(value) <= 50000 and len(cells[0]) < 55:
                rooms.append(
                    {
                        "room": cells[0],
                        "capacity": int(value),
                        "quote": " · ".join([cells[0], "剧院 " + cells[idx] + " 人"]),
                    }
                )
    return rooms


def service_quotes(text):
    """Extract unit and scope with the number. Other numbers are never booked as money."""
    offers = []
    for match in re.finditer(
        r"最低\s*(\d+)\s*人起\s*[·•]?\s*[¥￥]\s*(\d{1,5}(?:\.\d{1,2})?)\s*/\s*人(起)?",
        text,
    ):
        start = match.start()
        if any(
            k in text[max(0, start - 60) : start] for k in ["茶歇", "套餐", "下午茶"]
        ):
            offers.append(
                {
                    "kind": "餐饮茶歇",
                    "unit": "人",
                    "price": round(float(match[2]) * 100),
                    "minimum": int(match[1]),
                    "lower": bool(match[3]),
                    "quote": text[max(0, start - 12) : match.end() + 10],
                }
            )
    for match in re.finditer(
        r"单机位[（(]半天\s*4小时[）)].{0,42}?(\d{3,5})\s*元", text
    ):
        if "摄影" in match[0]:
            offers.append(
                {
                    "kind": "活动摄影",
                    "unit": "半天",
                    "price": int(match[1]) * 100,
                    "minimum": 1,
                    "lower": True,
                    "quote": match[0],
                }
            )
    return offers


async def capture(browser, url, html, phrase):
    """Open the fetched original document in a network-isolated browser, scroll and capture."""
    style = "<style>body{font:18px/1.7 Microsoft YaHei,sans-serif;color:#172531;background:white;padding:22px}td,th{border:1px solid #b9cacf;padding:6px 16px}table{border-collapse:collapse}img,iframe,video,svg{display:none}</style>"
    html = html.replace("</head>", style + "</head>", 1)
    context = await browser.new_context(
        java_script_enabled=False,
        viewport={"width": 1180, "height": 740},
        service_workers="block",
    )
    try:
        page = await context.new_page()

        async def limit(route):
            if (
                route.request.resource_type == "document"
                and route.request.frame == page.main_frame
            ):
                await route.fulfill(
                    status=200, content_type="text/html; charset=utf-8", body=html
                )
            else:
                await route.abort()

        await page.route("**/*", limit)
        await page.goto(url, wait_until="domcontentloaded", timeout=8000)
        marker = page.get_by_text(phrase, exact=False).first
        if await marker.count():
            await marker.scroll_into_view_if_needed(timeout=1800)
            await marker.evaluate(
                "(e)=>{e.style.background='#fff0a7';e.scrollIntoView({block:'center'})}"
            )
        name = new_id() + ".jpg"
        await page.screenshot(path=SHOTS / name, type="jpeg", quality=74, timeout=5000)
        return name
    finally:
        await context.close()


async def inspect_page(url, spec, role, browser):
    url, html = await fetch(url)
    soup = BeautifulSoup(html, "html.parser")
    title = (
        " ".join(soup.title.stripped_strings) if soup.title else urlsplit(url).hostname
    )[:100]
    text = " ".join(soup.stripped_strings)
    city = spec["city"]
    if city not in text[:1500] or any(
        s in title.lower()
        for s in ["just a moment", "captcha", "验证码", "access denied"]
    ):
        raise ValueError("未确认城市或网页受限")
    rooms = parse_rooms(soup) if role == "venue" else []
    offers = service_quotes(text) if role == "supply" else []
    if role == "venue" and not rooms:
        if not re.search("会议|宴会|会场|剧院", text[:650]):
            raise ValueError("无相关场地")
        excerpt = next(
            (
                s
                for s in soup.stripped_strings
                if re.search("会议厅|多功能厅|宴会厅", s)
            ),
            "",
        )
        if not excerpt:
            raise ValueError("未找到厅名")
        rooms = [{"room": "容量待核", "capacity": None, "quote": excerpt[:95]}]
    if role == "supply" and not offers:
        raise ValueError("未找到单位明确的价格")
    marker = (
        min(rooms, key=lambda room: abs((room["capacity"] or 0) - spec["guests"]))[
            "room"
        ]
        if rooms
        else ("茶歇套餐" if offers[0]["unit"] == "人" else "单机位")
    )
    shot = None
    if browser:
        try:
            shot = await asyncio.wait_for(capture(browser, url, html, marker), 11)
        except Exception:
            pass
    return {
        "id": new_id()[:10],
        "role": role,
        "url": url,
        "time": now(),
        "title": title,
        "rooms": rooms,
        "offers": offers,
        "shot": shot,
    }


async def open_browser():
    driver = await async_playwright().start()
    for channel in ("msedge", "chrome", None):
        try:
            return driver, await driver.chromium.launch(
                channel=channel, headless=True, timeout=6500
            )
        except Exception:
            continue
    await driver.stop()
    return None, None
