import scrapy
from scrapy_playwright.page import PageMethod

class DaumNewsSpider(scrapy.Spider):
    name = "daum_news"
    custom_settings = {

        # Playwright 설정
        "PLAYWRIGHT_BROWSER_TYPE": "chromium",
        "PLAYWRIGHT_LAUNCH_OPTIONS": {"headless": True},

        "PLAYWRIGHT_DEFAULT_NAVIGATION_TIMEOUT": 30 * 1000,  # 30초
        "PLAYWRIGHT_CONTEXTS": {
            "default": {
                "ignore_https_errors": True,
                "java_script_enabled": True,
                "viewport": {"width": 1280, "height": 720},
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/140.0.0.0 Safari/537.36"
            }
        },
    }

    start_urls = ["https://news.daum.net/"]

    async def start(self):
        for url in self.start_urls:
            yield scrapy.Request(
                url=url,
                meta={
                    "playwright": True,
                    "playwright_page_methods": [
                        PageMethod("wait_for_load_state", "networkidle"),
                    ],
                },
                callback=self.parse,
            )

    async def parse(self, response):
        """카테고리 수집"""
        page = response.meta["playwright_page"]
        await page.wait_for_selector("nav.section-gnb a.link_gnb", timeout=2000)
        elements = await page.query_selector_all("nav.section-gnb a.link_gnb")
        category_links = [await el.get_attribute("href") for el in elements if await el.get_attribute("href")]

        for category_url in category_links:
            if category_url.endswith(("/home", "/understanding", "/series")):
                continue
            category = category_url.strip("/").split("/")[-1]
            yield scrapy.Request(
                url=category_url,
                meta={
                    "playwright": True,
                    "playwright_page_methods": [
                        PageMethod("wait_for_load_state", "networkidle"),
                    ],
                    "category": category,
                },
                callback=self.parse_category,
            )

    async def parse_category(self, response):
        """카테고리 페이지 내 주요뉴스·최신뉴스·서브카테고리"""
        page = response.meta["playwright_page"]
        category = response.meta["category"]
        results = []

        # --- 주요뉴스 ---
        await self.parse_major_news(page, category, results)

        # --- 최신뉴스 ---
        await self.parse_latest_news(page, category, results)

        # --- 서브 카테고리 ---
        try:
            await page.wait_for_selector(
                "article.content-article div.box_comp.box_news_block div.box_tit a.link_tit",
                timeout=1000,
            )
            subcategories = await page.query_selector_all(
                "article.content-article div.box_comp.box_news_block div.box_tit a.link_tit"
            )
        except Exception as e:
            self.logger.warning(f"[경고] 서브 카테고리 수집 중 예외 발생 (category={category}): {e}")
            return

        sub_links = [await sc.get_attribute("href") for sc in subcategories if await sc.get_attribute("href")]
        for sub_url in sub_links:
            if not sub_url:
                continue
            subcategory = sub_url.strip("/").split("/")[-1]
            yield scrapy.Request(
                url=sub_url,
                meta={
                    "playwright": True,
                    "playwright_page_methods": [
                        PageMethod("wait_for_load_state", "networkidle"),
                    ],
                    "category": category,
                    "subcategory": subcategory,
                },
                callback=self.parse_subcategory,
            )

        # 결과 출력
        for item in results:
            yield item

    async def parse_subcategory(self, response):
        """서브 카테고리 내 주요뉴스 / (world 전용) 최신뉴스"""
        page = response.meta["playwright_page"]
        category = response.meta["category"]
        subcategory = response.meta["subcategory"]
        results = []

        await self.parse_sub_major_news(page, category, subcategory, results)
        if category == "world":
            await self.parse_sub_latest_news(page, category, subcategory, results)

        for item in results:
            yield item

    # ---------------------------
    # 개별 파서 (Playwright 기반)
    # ---------------------------

    async def parse_major_news(self, page, category, results):
        depth = 0
        last_url = None
        while depth < 25:
            try:
                await page.wait_for_selector(
                    "div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] ul.list_newsheadline2 a",
                    timeout=1000,
                )
                anchors = await page.query_selector_all(
                    "div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] ul.list_newsheadline2 a"
                )
            except Exception as e:
                self.logger.info(f"[정보] 주요뉴스 앵커가 없음 (category={category}, depth={depth}): {e}")
                return

            if not anchors:
                self.logger.info(f"[정보] 주요뉴스 앵커가 비어있음 (category={category}, depth={depth}) - 종료")
                return

            first_href = await anchors[0].get_attribute("href")
            if first_href == last_url:
                self.logger.info(f"[정보] 주요뉴스 모든 항목 순회 완료 (category={category}, depth={depth}) - 종료")
                return

            for a in anchors:
                url = await a.get_attribute("href")
                if not url:
                    continue
                results.append({"category": category, "subcategory": "", "block": "주요뉴스", "url": url, "depth": depth})

            if depth == 0 and first_href:
                last_url = first_href

            btn = await page.query_selector("div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] a.link_refresh")
            if not btn:
                self.logger.info(f"[정보] 주요뉴스 더보기 버튼 없음 (category={category}, depth={depth}) - 종료")
                return
            await btn.click()
            depth += 1

    async def parse_latest_news(self, page, category, results):
        depth = 0
        last_url = None
        while depth < 25:
            try:
                await page.wait_for_selector(
                    "div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] ul.list_newsbasic a, "
                    "div.box_comp.box_news_basic[data-tiara-custom*='최신뉴스'] ul.list_newsbasic a",
                    timeout=1000,
                )
                anchors = await page.query_selector_all(
                    "div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] ul.list_newsbasic a, "
                    "div.box_comp.box_news_basic[data-tiara-custom*='최신뉴스'] ul.list_newsbasic a"
                )
            except Exception as e:
                self.logger.info(f"[정보] 최신 뉴스 앵커가 없음 (category={category}, depth={depth}): {e}")
                return

            if not anchors:
                self.logger.info(f"[정보] 최신 뉴스 앵커가 비어있음 (category={category}, depth={depth}) - 종료")
                return

            first_href = await anchors[0].get_attribute("href")
            if first_href == last_url:
                self.logger.info(f"[정보] 최신 뉴스 모든 항목 순회 완료 (category={category}, depth={depth}) - 종료")
                return

            for a in anchors:
                url = await a.get_attribute("href")
                if not url:
                    continue
                results.append({"category": category, "subcategory": "", "block": "최신 뉴스", "url": url, "depth": depth})

            if depth == 0 and first_href:
                last_url = first_href

            btn = await page.query_selector(
                "div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] a.link_refresh, "
                "div.box_comp.box_news_basic[data-tiara-custom*='최신뉴스'] a.link_refresh"
            )
            if not btn:
                self.logger.info(f"[정보] 최신 뉴스 더보기 버튼 없음 (category={category}, depth={depth}) - 중단")
                return
            await btn.click()
            depth += 1

    async def parse_sub_major_news(self, page, category, subcategory, results):
        depth = 0
        last_url = None
        while depth < 25:
            try:
                await page.wait_for_selector(
                    "div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] ul.list_newsheadline2 a",
                    timeout=1000,
                )
                anchors = await page.query_selector_all(
                    "div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] ul.list_newsheadline2 a"
                )
            except Exception as e:
                self.logger.info(f"[정보] 서브 주요뉴스 앵커가 없음 (category={category}, subcategory={subcategory}, depth={depth}): {e}")
                return

            if not anchors:
                self.logger.info(f"[정보] 서브 주요뉴스 앵커가 비어있음 (category={category}, subcategory={subcategory}, depth={depth}) - 종료")
                return

            first_href = await anchors[0].get_attribute("href")
            if first_href == last_url:
                self.logger.info(f"[정보] 서브 주요뉴스 모든 항목 순회 완료 (category={category}, subcategory={subcategory}, depth={depth}) - 종료")
                return

            for a in anchors:
                url = await a.get_attribute("href")
                if not url:
                    continue
                results.append({"category": category, "subcategory": subcategory, "block": "주요뉴스", "url": url, "depth": depth})

            if depth == 0 and first_href:
                last_url = first_href

            btn = await page.query_selector("div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] a.link_refresh")
            if not btn:
                self.logger.info(f"[정보] 서브 주요뉴스 더보기 버튼 없음 (category={category}, subcategory={subcategory}, depth={depth}) - 종료")
                return
            await btn.click()
            depth += 1

    async def parse_sub_latest_news(self, page, category, subcategory, results):
        depth = 0
        last_url = None
        while depth < 25:
            try:
                await page.wait_for_selector(
                    "div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] ul.list_newsbasic a",
                    timeout=1000,
                )
                anchors = await page.query_selector_all(
                    "div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] ul.list_newsbasic a"
                )
            except Exception as e:
                self.logger.info(f"[정보] 서브 최신뉴스 앵커가 없음 (category={category}, subcategory={subcategory}, depth={depth}): {e}")
                return

            if not anchors:
                self.logger.info(f"[정보] 서브 최신뉴스 앵커가 비어있음 (category={category}, subcategory={subcategory}, depth={depth}) - 종료")
                return

            first_href = await anchors[0].get_attribute("href")
            if first_href == last_url:
                self.logger.info(f"[정보] 서브 최신뉴스 모든 항목 순회 완료 (category={category}, subcategory={subcategory}, depth={depth}) - 종료")
                return

            for a in anchors:
                url = await a.get_attribute("href")
                if not url:
                    continue
                results.append({"category": category, "subcategory": subcategory, "block": "최신뉴스", "url": url, "depth": depth})

            if depth == 0 and first_href:
                last_url = first_href

            btn = await page.query_selector("div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] a.link_refresh")
            if not btn:
                self.logger.info(f"[정보] 서브 최신뉴스 더보기 버튼 없음 (category={category}, subcategory={subcategory}, depth={depth}) - 중단")
                return
            await btn.click()
            depth += 1
