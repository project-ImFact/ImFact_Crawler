import asyncio
import aiohttp
from aiohttp import ClientSession
import json
import re
import time
from pathlib import Path
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup
import logging

class DaumNewsParser:
    def __init__(self):
        # -----------------------------
        # 설정
        # -----------------------------
        self.NEWS_URLS_JSONL = "news_urls.jsonl"     # Playwright 수집 결과
        self.NEWS_CURATED_JSONL   = "news_curated.jsonl"  # 1줄 1기사 JSON
        self.NEWS_CURATED_CSV     = "news_curated.csv"    # 요약 CSV
        self.REQ_TIMEOUT = 10
        self.TIMEOUT = aiohttp.ClientTimeout(total=self.REQ_TIMEOUT)
        self.MAX_RETRIES = 2
        self.MAX_CONCURRENCY = 50  # 동시에 처리할 요청 수

        self.HEADERS = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/140.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "ko-KR,ko;q=0.9",
            "Referer": "https://news.daum.net/",
        }

        self.NAME_MATCH_RE = re.compile(r"^[가-힣]{2,3}$")
        self.EMAIL_END_RE = re.compile(r"\(?[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\)?$")
        self.CLEAN_WS = re.compile(r"\s+")

        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%H:%M:%S",
        )

    # -----------------------------
    # 유틸 함수
    # -----------------------------
    def load_urls(self, path: str):
        p = Path(path)
        data = []
        if p.suffix.lower() == ".jsonl":
            with p.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        data.append(json.loads(line))
                    except Exception:
                        continue
        else:
            try:
                text = p.read_text(encoding="utf-8")
                data = json.loads(text)
            except Exception:
                data = []

        seen = set()
        rows = []
        for row in data:
            u = row.get("url")
            if not u or u in seen:
                continue
            seen.add(u)
            rows.append({
                "category": row.get("category"),
                "subcategory": row.get("subcategory"),
                "block": row.get("block"),
                "url": u,
            })
        return rows


    def text_or_none(self, el):
        return el.get_text(strip=True) if el else None


    def clean_text(self, s: str | None):
        if not s:
            return None
        s = s.replace("\u200b", " ")
        s = self.CLEAN_WS.sub(" ", s).strip()
        return s if s else None


    def parse_og_meta(self, soup: BeautifulSoup, prop: str) -> str | None:
        tag = soup.find("meta", attrs={"property": prop})
        if tag:
            content = tag.get("content")
            if isinstance(content, list):
                content = " ".join(content)
            if isinstance(content, str):
                return content.strip()
        return None


    def parse_datetime(self, dt_text: str | None):
        if not dt_text:
            return None
        dt_text = dt_text.strip()
        if re.fullmatch(r"\d{14}", dt_text):
            y, mo, d = int(dt_text[:4]), int(dt_text[4:6]), int(dt_text[6:8])
            h, mi, s = int(dt_text[8:10]), int(dt_text[10:12]), int(dt_text[12:14])
            return datetime(y, mo, d, h, mi, s, tzinfo=timezone(timedelta(hours=9))).isoformat()
        try:
            dt = datetime.strptime(dt_text, "%Y-%m-%d %H:%M:%S")
            return dt.replace(tzinfo=timezone(timedelta(hours=9))).isoformat()
        except Exception:
            pass
        try:
            nums = list(map(int, re.findall(r"\d+", dt_text)))
            if len(nums) >= 5:
                y, mo, d, h, mi = nums[:5]
                return datetime(y, mo, d, h, mi, tzinfo=timezone(timedelta(hours=9))).isoformat()
        except Exception:
            pass
        return None


    def extract_body_text(self, article_view):
        if not article_view:
            return None
        lines = []
        summary = article_view.find_previous("strong", class_="summary_view")
        if summary:
            lead = self.clean_text(summary.get_text(" ", strip=True))
            if lead:
                lines.append(lead)
        for node in article_view.find_all(["p", "blockquote"], recursive=True):
            txt = self.clean_text(node.get_text(" ", strip=True))
            if not txt:
                continue
            if "기자" in txt and self.EMAIL_END_RE.search(txt):
                continue
            lines.append(txt)
        if lines and ("기자" in lines[-1] and len(lines[-1]) < 40):
            lines = lines[:-1]
        body = "\n".join(lines).strip()
        return body or None


    def parse_article(self, html: str, url: str, category_hint: str | None = None):
        soup = BeautifulSoup(html, "lxml")
        title = self.clean_text(self.text_or_none(soup.select_one("h3.tit_view")) or self.parse_og_meta(soup, "og:title"))
        press = self.clean_text(self.text_or_none(soup.select_one("h1.doc-title a#kakaoServiceLogo")) or self.parse_og_meta(soup, "og:article:author"))

        reporter = None
        span = soup.select_one(".info_view .txt_info")
        if span:
            txt = span.get_text(" ", strip=True)
            if "기자" in txt or self.EMAIL_END_RE.search(txt) or self.NAME_MATCH_RE.match(txt.replace(" ", "")):
                reporter = self.clean_text(txt)
        if not reporter:
            last_text = soup.select_one(".article_view [dmcf-ptype='general']:last-child")
            if last_text:
                t = last_text.get_text(" ", strip=True).lstrip("/").strip()
                if "기자" in t or self.EMAIL_END_RE.search(t):
                    reporter = self.clean_text(t)

        time_text = self.text_or_none(soup.select_one(".info_view .num_date")) or self.parse_og_meta(soup, "og:regDate")
        reg_datetime = self.parse_datetime(time_text)
        doc_id = soup.find("meta", attrs={"property": "mccp:docId"})
        doc_id = doc_id["content"] if doc_id and doc_id.get("content") else None
        article_view = soup.select_one(".article_view")
        body = self.extract_body_text(article_view)
        summary = self.text_or_none(soup.select_one("strong.summary_view"))

        return {
            "url": url,
            "doc_id": doc_id,
            "title": title,
            "press": press,
            "reporter": reporter,
            "reg_datetime": reg_datetime,
            "summary": summary,
            "body": body,
        }


    def to_csv_row(self, d: dict):
        def esc(x):
            if x is None:
                return ""
            return '"' + str(x).replace('"', '""').replace("\n", "\\n") + '"'
        cols = [
            "doc_id",
            "url",
            "category",
            "subcategory",
            "block",
            "title",
            "press",
            "reporter",
            "reg_datetime",
            "summary",
            "body",
        ]
        return ",".join(esc(d.get(c)) for c in cols)


    # -----------------------------
    # 비동기 HTTP 및 처리
    # -----------------------------
    async def fetch(self, session: ClientSession, url: str):
        for i in range(self.MAX_RETRIES):
            try:
                async with session.get(url, timeout=self.TIMEOUT) as resp:
                    if resp.status == 200:
                        return await resp.text()
            except Exception:
                await asyncio.sleep(0.5 * (i + 1))
        return None


    async def process_article(self, session, sem, row):
        async with sem:
            url = row["url"]
            html = await self.fetch(session, url)
            if not html:
                return None
            try:
                article = self.parse_article(html, url, row.get("category"))
                if not any([article["url"], article["title"], article["body"], article["press"]]):
                    raise ValueError("필수 필드 추출 실패")
                article.update({
                    "category": row.get("category"),
                    "subcategory": row.get("subcategory"),
                    "block": row.get("block"),
                    "reliability_score": None,
                })
                return article
            except Exception as e:
                logging.error(f"[실패] {url}: {e}")
                return None

    async def run(self):
        start = time.time()

        urls = self.load_urls(self.NEWS_URLS_JSONL)
        print(f"총 URL(중복제거): {len(urls)}")

        sem = asyncio.Semaphore(self.MAX_CONCURRENCY)
        connector = aiohttp.TCPConnector(limit=self.MAX_CONCURRENCY, ssl=False)

        async with ClientSession(headers=self.HEADERS, connector=connector) as session:
            tasks = [self.process_article(session, sem, row) for row in urls]
            results = await asyncio.gather(*tasks)

        ok = 0
        with open(self.NEWS_CURATED_JSONL, "w", encoding="utf-8") as jf, open(self.NEWS_CURATED_CSV, "w", encoding="utf-8") as cf:
            cf.write("doc_id,url,category,subcategory,block,title,press,reporter,reg_datetime,summary,body\n")
            for a in results:
                if not a:
                    continue
                jf.write(json.dumps(a, ensure_ascii=False) + "\n")
                cf.write(self.to_csv_row(a) + "\n")
                ok += 1

        print("\n===================================\n")

        print("[완료] 파싱 완료")
        print(f"성공 {ok}건, 실패 {len(urls) - ok}건")
        print(f"- JSONL: {self.NEWS_CURATED_JSONL}")
        print(f"- CSV   : {self.NEWS_CURATED_CSV}")

        end = time.time()
        print(f"실행 시간: {end - start:.2f}초")

        print("\n===================================\n")
