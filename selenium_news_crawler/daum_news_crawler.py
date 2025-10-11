import json
import os
import tempfile
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

class DaumNewsCrawler:
    def __init__(self, headless=True):
        self.NEWS_URLS_JSONL = "news_urls.jsonl"
        self.cat_list = []

        options = webdriver.ChromeOptions()
        if headless:
            options.add_argument("--headless=new")
        options.add_argument("--start-maximized")
        options.add_argument("--disable-blink-features=AutomationControlled")
        self.driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
        self.wait = WebDriverWait(self.driver, 10)  # 최대 10초까지 기다림

    def parse_major_news(self, category, results):
        depth = 0
        last_url = None
        while depth < 25:
            # 주요뉴스 기사 URL 수집
            try:
                anchors = WebDriverWait(self.driver, 0.1).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] ul.list_newsheadline2 a"))
                )
            except Exception as e:
                print(f"[정보] 주요뉴스 앵커가 없음 (category={category}, depth={depth}): \n{e}")
                return

            if not anchors:
                print(f"[정보] 주요뉴스 앵커가 비어있음 (category={category}, depth={depth}) - 종료")
                return

            if anchors[0].get_attribute("href") == last_url:
                # 새 뉴스가 안 뜨면 바로 종료
                print(f"[정보] 주요뉴스 모든 항목 순회 완료 (category={category}, depth={depth}) - 종료")
                return

            for a in anchors:
                url = a.get_attribute("href")
                if not url:
                    continue
                results.append({"category": category, "subcategory": "", "block": "주요뉴스", "url": url, "depth": depth})

            if depth == 0:
                last_url = anchors[0].get_attribute("href")

            # "새로운 뉴스" 버튼 클릭 → 새로운 URL 등장 기다림
            try:
                btn = self.driver.find_element(By.CSS_SELECTOR, "div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] a.link_refresh")
                btn.click()
            except Exception as e:
                print(f"[정보] 주요뉴스 더보기 버튼 없음 (category={category}, depth={depth}): \n{e} - 종료")
                self.cat_list.append(category)
                return

            depth += 1
    
    def parse_latest_news(self, category, results):
        depth = 0
        last_url = None
        while depth < 25:
            try:
                anchors = WebDriverWait(self.driver, 0.1).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR,
                        "div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] ul.list_newsbasic a, "
                        "div.box_comp.box_news_basic[data-tiara-custom*='최신뉴스'] ul.list_newsbasic a"))
                )
            except Exception as e:
                # 최신 뉴스 블록이 없으면 종료
                print(f"[정보] 최신 뉴스 앵커가 없음 (category={category}, depth={depth}): \n{e}")
                return

            if not anchors:
                print(f"[정보] 최신 뉴스 앵커가 비어있음 (category={category}, depth={depth}) - 종료")
                return

            if anchors[0].get_attribute("href") == last_url:
                # 새 뉴스가 안 뜨면 바로 종료
                print(f"[정보] 최신 뉴스 모든 항목 순회 완료 (category={category}, depth={depth}) - 종료")
                return

            for a in anchors:
                url = a.get_attribute("href")
                if not url:
                    continue
                results.append({"category": category, "subcategory": "", "block": "최신 뉴스", "url": url, "depth": depth})

            if depth == 0:
                last_url = anchors[0].get_attribute("href")

            # "새로운 뉴스" 버튼 클릭 → 새로운 URL 등장 기다림
            try:
                btn = self.driver.find_element(By.CSS_SELECTOR, "div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] a.link_refresh, "
                                                                "div.box_comp.box_news_basic[data-tiara-custom*='최신뉴스'] a.link_refresh")
                btn.click()
            except Exception as e:
                print(f"[정보] 최신 뉴스 더보기 버튼 없음 (category={category}, depth={depth}): \n{e} - 중단")
                self.cat_list.append(category)
                return       

            depth += 1

    def parse_sub_major_news(self, category, subcategory, results):
        depth = 0
        last_url = None
        while depth < 25:
            try:
                anchors = WebDriverWait(self.driver, 0.1).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR,
                        "div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] ul.list_newsheadline2 a"))
                )
            except Exception as e:
                print(f"[정보] 서브 주요뉴스 앵커가 없음 (category={category}, subcategory={subcategory}, depth={depth}): \n{e}")
                return

            if not anchors:
                print(f"[정보] 서브 주요뉴스 앵커가 비어있음 (category={category}, subcategory={subcategory}, depth={depth}) - 종료")
                return
            
            if anchors[0].get_attribute("href") == last_url:
                # 새 뉴스가 안 뜨면 종료
                print(f"[정보] 서브 주요뉴스 모든 항목 순회 완료 (category={category}, subcategory={subcategory}, depth={depth}) - 종료")
                return

            for a in anchors:
                url = a.get_attribute("href")
                if not url:
                    continue
                results.append({"category": category, "subcategory": subcategory, "block": "주요뉴스", "url": url, "depth": depth})

            if depth == 0:
                last_url = anchors[0].get_attribute("href")
 
            try:
                btn = self.driver.find_element(By.CSS_SELECTOR,
                    "div.box_comp.box_news_headline2[data-tiara-custom*='주요뉴스'] a.link_refresh")
                btn.click()
            except Exception as e:
                print(f"[정보] 서브 주요뉴스 더보기 버튼 없음 (category={category}, subcategory={subcategory}, depth={depth}): \n{e} - 종료")
                self.cat_list.append(subcategory)
                return

            depth += 1

    def parse_sub_latest_news(self, category, subcategory, results):
        depth = 0
        last_url = None
        while depth < 25:
            try:
                anchors = WebDriverWait(self.driver, 0.1).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR,
                        "div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] ul.list_newsbasic a"))
                )
            except Exception as e:
                # 최신 뉴스 블록이 없으면 종료
                print(f"[정보] 서브 최신뉴스 앵커가 없음 (category={category}, subcategory={subcategory}, depth={depth}): \n{e}")
                return

            if not anchors:
                print(f"[정보] 서브 최신뉴스 앵커가 비어있음 (category={category}, subcategory={subcategory}, depth={depth}) - 종료")
                return

            if anchors[0].get_attribute("href") == last_url:
                # 새 뉴스가 안 뜨면 종료
                print(f"[정보] 서브 최신뉴스 모든 항목 순회 완료 (category={category}, subcategory={subcategory}, depth={depth}) - 종료")
                return

            for a in anchors:
                url = a.get_attribute("href")
                if not url:
                    continue
                results.append({"category": category, "subcategory": subcategory, "block": "최신뉴스", "url": url, "depth": depth})

            if depth == 0:
                last_url = anchors[0].get_attribute("href")

            # "새로운 뉴스" 버튼 클릭
            try:
                btn = self.driver.find_element(
                    By.CSS_SELECTOR,
                    "div.box_comp.box_news_basic[data-tiara-custom*='최신 뉴스'] a.link_refresh")
                btn.click()
            except Exception as e:
                print(f"[정보] 서브 최신뉴스 더보기 버튼 없음 (category={category}, subcategory={subcategory}, depth={depth}): \n{e} - 중단")
                self.cat_list.append(subcategory)
                return

            depth += 1

    def quit(self):
        self.driver.quit()


    def crawl(self):
        self.driver.get("https://news.daum.net/")

        # 카테고리 수집
        try:
            categories = WebDriverWait(self.driver, 0.1).until(
                EC.presence_of_all_elements_located((By.CSS_SELECTOR, "nav.section-gnb a.link_gnb"))
            )
        except Exception as e:
            print(f"[오류] 카테고리 수집 중 예외 발생: \n{e}")
            return
        
        # get_attribute가 None이 아닌 경우만 처리하고 공백 제거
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

            self.driver.get(category_url)

            # 주요뉴스 크롤링
            self.parse_major_news(category, results)

            # 최신뉴스 크롤링
            self.parse_latest_news(category, results)

            # 세부 카테고리 수집
            try:
                subcategories = WebDriverWait(self.driver, 0.1).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR, "article.content-article div.box_comp.box_news_block div.box_tit a.link_tit"))
                )
            except Exception as e:
                print(f"[경고] 서브 카테고리 수집 중 예외 발생 (category={category}): \n{e}")
                return
            
            # get_attribute가 None이 아닌 경우만 처리하고 공백 제거
            subcategory_links = []
            for sc in subcategories:
                href = sc.get_attribute("href")
                if href:
                    subcategory_links.append(href.strip())

            for sub_url in subcategory_links:
                # url이 비어있으면 건너뜀
                if not sub_url:
                    continue

                subcategory = sub_url.strip("/").split("/")[-1]
                print(f"[서브 카테고리] {subcategory}")

                self.driver.get(sub_url)

                # 서브 카테고리의 주요뉴스 크롤링
                self.parse_sub_major_news(category, subcategory, results)

                # 서브 카테고리(국제)의 최신뉴스 크롤링
                if category == "world":
                    self.parse_sub_latest_news(category, subcategory, results)

        return results
    
    def run(self):
        start = time.time()

        data = self.crawl()
        self.quit()

        if not data:
            print("[경고] 수집된 데이터가 없습니다.")
            return None

        # JSONL 저장 (덮어쓰기, 원자적 교체)
        try:
            with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8") as tmp:
                for item in data:
                    tmp.write(json.dumps(item, ensure_ascii=False) + "\n")
                tmp_path = tmp.name

            os.replace(tmp_path, self.NEWS_URLS_JSONL)
        finally:
            # 혹시라도 replace 전에 죽었을 경우 cleanup
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

        print("\n===================================\n")

        print("[완료] 크롤링 완료")
        print(f"총 수집된 기사 수: {len(data)}")
        print(f"결과가 {self.NEWS_URLS_JSONL} 파일에 저장되었습니다.")
        print("수집 실패 카테고리:", set(self.cat_list))

        end = time.time()
        print(f"실행 시간: {end - start:.4f}초")

        print("\n===================================\n")

