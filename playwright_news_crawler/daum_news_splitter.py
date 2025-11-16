import asyncio
import aiohttp
from aiohttp import ClientSession
import json
import re
import time
from pathlib import Path
from bs4 import BeautifulSoup
import logging
import boto3

class DaumNewsSplitter:
    def __init__(self):
        self.NEWS_URLS_JSONL = "news_urls.jsonl"
        self.NEWS_SPLITTED_JSONL = "news_splitted.jsonl"
        self.CLOUDFRONT_DOMAIN_NAME = "d169623rfmadt6.cloudfront.net"
        self.REQ_TIMEOUT = 10
        self.TIMEOUT = aiohttp.ClientTimeout(total=self.REQ_TIMEOUT)
        self.MAX_RETRIES = 2
        self.MAX_CONCURRENCY = 50

        self.HEADERS = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/140.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "ko-KR,ko;q=0.9",
            "Referer": "https://news.daum.net/",
        }

        self.s3_client = boto3.client("s3")

        self.EMAIL_END_RE = re.compile(r"\(?[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\)?$")
        self.CLEAN_WS = re.compile(r"\s+")

        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%H:%M:%S",
        )

    def clean_text(self, s: str | None):
        if not s:
            return None
        s = s.replace("\u200b", " ")
        s = self.CLEAN_WS.sub(" ", s).strip()
        return s or None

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
        seen = set()
        rows = []
        for row in data:
            url = row.get("url")
            if not url or url in seen:
                continue
            seen.add(url)
            rows.append({"url": url})
                   
        return rows

    async def download_and_upload_image(self, session, img_url: str, doc_id: str):
        try:
            async with session.get(img_url, headers=self.HEADERS) as resp:
                if resp.status != 200:
                    return None
                content = await resp.read()
        except Exception:
            return None

        filename = f"image_{int(time.time()*1000)}.{img_url.lower().split('.')[-1]}"
        s3_bucket = "imfact-news-images"
        s3_key = f"{doc_id}/{filename}"
        content_type = f"image/{img_url.lower().split('.')[-1]}"

        try:
            self.s3_client.put_object(
                Bucket=s3_bucket,
                Key=s3_key,
                Body=content,
                ContentType=content_type,
                ACL="public-read",
            )
        except Exception as e:
            print("S3 업로드 실패:", e)
            return None

        return f"https://{self.CLOUDFRONT_DOMAIN_NAME}/{s3_key}"

    async def parse_article_body(self, session, html: str):
        soup = BeautifulSoup(html, "lxml")

        doc_id = soup.find("meta", attrs={"property": "mccp:docId"})
        doc_id = doc_id["content"] if (doc_id and doc_id.get("content")) else None

        article_view = soup.select_one(".article_view")
        if not article_view:
            return doc_id, []

        body_items = []

        nodes = article_view.find_all(["p", "div", "figure"], recursive=True)

        for node in nodes:
            if node.name == "figure":
                img_tag = node.find("img")
                if not img_tag:
                    continue

                src = img_tag.get("data-org-src") or img_tag.get("src")
                if not src:
                    continue

                s3_url = await self.download_and_upload_image(session, src, doc_id)
                if not s3_url:
                    continue

                caption_tag = node.find("figcaption")
                caption = self.clean_text(caption_tag.get_text(" ", strip=True)) if caption_tag else None

                body_items.append({
                    "type": "image",
                    "src": s3_url,
                    "caption": caption,
                })
                continue

            if node.name in ["p", "div"]:
                if node.name == "div" and node.get("dmcf-ptype") != "general":
                    continue

                txt = self.clean_text(node.get_text(" ", strip=True))
                if not txt:
                    continue

                if "기자" in txt and self.EMAIL_END_RE.search(txt):
                    continue
                if self.EMAIL_END_RE.search(txt):
                    continue

                body_items.append({
                    "type": "text",
                    "content": txt,
                })

        return doc_id, body_items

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
                doc_id, body = await self.parse_article_body(session, html)
                if not doc_id and not body:
                    raise ValueError("본문 파싱 실패")

                return {
                    "doc_id": doc_id,
                    "body": body,
                }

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

        jsonl_data = ""

        for item in results:
            if not item:
                continue
            jsonl_data += json.dumps(item, ensure_ascii=False) + "\n"

        self.s3_client.put_object(
            Bucket="imfact-news",
            Key=f"splitted/news_splitted.jsonl",
            Body=jsonl_data.encode("utf-8"),
            ContentType="application/json",
        )

        print("\n===================================\n")
        print("[완료] 파싱 완료")
        print(f"- JSONL: {self.NEWS_SPLITTED_JSONL}")
        print(f"실행 시간: {time.time() - start:.2f}초")
        print("\n===================================\n")