import json
import os
import tempfile
import time
from playwright.sync_api import sync_playwright


class DaumNewsCrawler:
    def __init__(self, headless=True):
        self.NEWS_URLS_JSONL = "news_urls.jsonl"
        self.BASE_URL = "https://news.daum.net"
        self.cat_list = []

        self.headless = headless
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(
            headless=self.headless,
            args=["--disable-dev-shm-usage", "--no-sandbox"]
            )
        self.context = self.browser.new_context()
        self.page = self.context.new_page()

    def parse_major_news(self, category, results):
        depth = 0
        last_url = None
        while depth < 25:
            try:
                self.page.wait_for_selector("div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] ul.list_newsheadline2 a", timeout=3000)
                anchors = self.page.query_selector_all("div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] ul.list_newsheadline2 a")
            except Exception as e:
                print(f"[정보] 주요뉴스 앵커가 없음 (category={category}, depth={depth}): \n{e}")
                return

            if not anchors:
                print(f"[정보] 주요뉴스 앵커가 비어있음 (category={category}, depth={depth}) - 종료")
                return

            first_href = anchors[0].get_attribute("href") if anchors else None
            if first_href == last_url:
                print(f"[정보] 주요뉴스 모든 항목 순회 완료 (category={category}, depth={depth}) - 종료")
                return

            for a in anchors:
                url = a.get_attribute("href")
                if not url:
                    continue
                results.append({"category": category, "subcategory": "", "block": "주요뉴스", "url": url, "depth": depth})

            if depth == 0 and first_href:
                last_url = first_href

            btn = self.page.query_selector("div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] a.link_refresh")
            if not btn:
                print(f"[정보] 주요뉴스 더보기 버튼 없음 (category={category}, depth={depth}): - 종료")
                self.cat_list.append(category)
                return
            else:
                btn.click()
                depth += 1

    def parse_latest_news(self, category, results):
        depth = 0
        last_url = None
        while depth < 25:
            try:
                self.page.wait_for_selector(
                    "div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] ul.list_newsbasic a, "
                    "div.box_comp.box_news_basic[data-tiara-custom*='최신뉴스'] ul.list_newsbasic a", timeout=3000)
                anchors = self.page.query_selector_all(
                    "div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] ul.list_newsbasic a, "
                    "div.box_comp.box_news_basic[data-tiara-custom*='최신뉴스'] ul.list_newsbasic a")
            except Exception as e:
                print(f"[정보] 최신 뉴스 앵커가 없음 (category={category}, depth={depth}): \n{e}")
                return

            if not anchors:
                print(f"[정보] 최신 뉴스 앵커가 비어있음 (category={category}, depth={depth}) - 종료")
                return

            first_href = anchors[0].get_attribute("href") if anchors else None
            if first_href == last_url:
                print(f"[정보] 최신 뉴스 모든 항목 순회 완료 (category={category}, depth={depth}) - 종료")
                return

            for a in anchors:
                url = a.get_attribute("href")
                if not url:
                    continue
                results.append({"category": category, "subcategory": "", "block": "최신 뉴스", "url": url, "depth": depth})

            if depth == 0 and first_href:
                last_url = first_href


            btn = self.page.query_selector(
                "div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] a.link_refresh, "
                "div.box_comp.box_news_basic[data-tiara-custom*='최신뉴스'] a.link_refresh")
            if not btn:
                print(f"[정보] 최신 뉴스 더보기 버튼 없음 (category={category}, depth={depth}): - 중단")
                self.cat_list.append(category)
                return
            else:
                btn.click()
                depth += 1

    def parse_sub_major_news(self, category, subcategory, results):
        depth = 0
        last_url = None
        while depth < 25:
            try:
                self.page.wait_for_selector(
                    "div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] ul.list_newsheadline2 a", timeout=3000)
                anchors = self.page.query_selector_all(
                    "div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] ul.list_newsheadline2 a")
            except Exception as e:
                print(f"[정보] 서브 주요뉴스 앵커가 없음 (category={category}, subcategory={subcategory}, depth={depth}): \n{e}")
                return

            if not anchors:
                print(f"[정보] 서브 주요뉴스 앵커가 비어있음 (category={category}, subcategory={subcategory}, depth={depth}) - 종료")
                return

            first_href = anchors[0].get_attribute("href") if anchors else None
            if first_href == last_url:
                print(f"[정보] 서브 주요뉴스 모든 항목 순회 완료 (category={category}, subcategory={subcategory}, depth={depth}) - 종료")
                return

            for a in anchors:
                url = a.get_attribute("href")
                if not url:
                    continue
                results.append({"category": category, "subcategory": subcategory, "block": "주요뉴스", "url": url, "depth": depth})

            if depth == 0 and first_href:
                last_url = first_href

            btn = self.page.query_selector("div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] a.link_refresh")
            if not btn:
                print(f"[정보] 서브 주요뉴스 더보기 버튼 없음 (category={category}, subcategory={subcategory}, depth={depth}): - 종료")
                self.cat_list.append(subcategory)
                return
            else:
                btn.click()
                depth += 1

    def parse_sub_latest_news(self, category, subcategory, results):
        depth = 0
        last_url = None
        while depth < 25:
            try:
                self.page.wait_for_selector(
                    "div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] ul.list_newsbasic a", timeout=3000)
                anchors = self.page.query_selector_all(
                    "div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] ul.list_newsbasic a")
            except Exception as e:
                print(f"[정보] 서브 최신뉴스 앵커가 없음 (category={category}, subcategory={subcategory}, depth={depth}): \n{e}")
                return

            if not anchors:
                print(f"[정보] 서브 최신뉴스 앵커가 비어있음 (category={category}, subcategory={subcategory}, depth={depth}) - 종료")
                return

            first_href = anchors[0].get_attribute("href") if anchors else None
            if first_href == last_url:
                print(f"[정보] 서브 최신뉴스 모든 항목 순회 완료 (category={category}, subcategory={subcategory}, depth={depth}) - 종료")
                return

            for a in anchors:
                url = a.get_attribute("href")
                if not url:
                    continue
                results.append({"category": category, "subcategory": subcategory, "block": "최신뉴스", "url": url, "depth": depth})

            if depth == 0 and first_href:
                last_url = first_href

            btn = self.page.query_selector(
                "div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] a.link_refresh")
            if not btn:
                print(f"[정보] 서브 최신뉴스 더보기 버튼 없음 (category={category}, subcategory={subcategory}, depth={depth}): - 중단")
                self.cat_list.append(subcategory)
                return
            else:
                btn.click()
                depth += 1

    def quit(self):
        self.browser.close()
        self.playwright.stop()

    def crawl(self):
        self.page.goto(self.BASE_URL)
        self.page.wait_for_load_state("networkidle")  # 페이지 완전 로드 대기

        try:
            self.page.wait_for_selector("nav.section-gnb a.link_gnb", timeout=3000)
            categories = self.page.query_selector_all("nav.section-gnb a.link_gnb")
        except Exception as e:
            print(f"[오류] 카테고리 수집 중 예외 발생: \n{e}")
            return

        category_links = []
        for c in categories:
            href = c.get_attribute("href")
            if href:
                category_links.append(href.strip())

        results = []

        for category_url in category_links:
            if category_url.endswith("/home") or category_url.endswith("/understanding") or category_url.endswith("/series"):
                continue

            category = category_url.strip("/").split("/")[-1]
            print(f"[카테고리] {category}")

            self.page.goto(self.BASE_URL + category_url)
            self.page.wait_for_load_state("networkidle")  # 페이지 완전 로드 대기

            self.parse_major_news(category, results)

            self.parse_latest_news(category, results)

            try:
                self.page.wait_for_selector(
                    "article.content-article div.box_comp.box_news_block div.box_tit a.link_tit", timeout=3000)
                subcategories = self.page.query_selector_all(
                    "article.content-article div.box_comp.box_news_block div.box_tit a.link_tit")
            except Exception as e:
                print(f"[경고] 서브 카테고리 수집 중 예외 발생 (category={category}): \n{e}")
                return

            subcategory_links = []
            for sc in subcategories:
                href = sc.get_attribute("href")
                if href:
                    subcategory_links.append(href.strip())

            for sub_url in subcategory_links:
                if not sub_url:
                    continue

                subcategory = sub_url.strip("/").split("/")[-1]
                print(f"[서브 카테고리] {subcategory}")

                self.page.goto(sub_url)
                self.page.wait_for_load_state("networkidle")  # 페이지 완전 로드 대기

                self.parse_sub_major_news(category, subcategory, results)

                if category == "world":
                    self.parse_sub_latest_news(category, subcategory, results)

        return results

    def run(self):
        start = time.time()

        data = self.crawl()
        self.quit()

        if not data:
            print("[경고] 수집 중 오류 발생 - 종료")
            return None

        print("\n===================================\n")
        print("[크롤링 완료]")
        print(f"총 수집된 기사 수: {len(data)}")
        print("수집 실패 카테고리:", self.cat_list)
        end = time.time()
        print(f"실행 시간: {end - start:.4f}초")
        print("\n===================================\n")


        counts = {}

        for d in data:
            if d["subcategory"].strip():
                counts[d["subcategory"]] = counts.get(d["subcategory"], 0) + 1
            elif d["category"].strip():
                counts[d["category"]] = counts.get(d["category"], 0) + 1

        for k in counts:
            counts[k] = counts[k] // 10

        new_data = []
        cat_count = {}

        for d in data:
            cat = d["category"].strip()
            sub = d["subcategory"].strip()
            key = sub if sub else cat
            if not key:
                continue
            if counts.get(key, 0) > 0 or cat_count.get(cat, 0) < 20:
                new_data.append(d)
                counts[key] = counts.get(key, 0) - 1
                cat_count[cat] = cat_count.get(cat, 0) + 1

        filtered_category = {}
        filtered_subcategory = {}

        for d in new_data:
            cat = d["category"].strip()
            filtered_category[cat] = filtered_category.get(cat, 0) + 1

        print("\n===================================\n")
        print("[필터링 완료]")
        print(f"총 기사 수 (필터링 후): {len(new_data)}")
        print("필터링 후 카테고리별 기사 수:")
        for cat, cnt in sorted(filtered_category.items(), key=lambda x: (-x[1], x[0])):
            print(f"{cat:20} {cnt}")
        print("\n===================================\n")

        try:
            with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8") as tmp:
                for item in data:
                    tmp.write(json.dumps(item, ensure_ascii=False) + "\n")
                tmp_path = tmp.name

            os.replace(tmp_path, self.NEWS_URLS_JSONL)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

        print("\n===================================\n")
        print("[저장 완료]")
        print(f"결과가 {self.NEWS_URLS_JSONL} 파일에 저장됨.")
        print("\n===================================\n")


if __name__ == "__main__":
    crawler = DaumNewsCrawler(headless=True)
    crawler.run()
