from daum_news_crawler import DaumNewsCrawler
from daum_news_parser import DaumNewsParser
from daum_news_splitter import DaumNewsSplitter
import asyncio
import time

if __name__ == "__main__":
    print("\n===================================\n")
    print("[Crawling 시작]")
    start = time.time()
    crawler = DaumNewsCrawler()
    crawler.run()
    end = time.time()
    print(f"Crawling 실행 시간: {end - start:.4f}초")
    print("\n===================================\n")


    print("\n===================================\n")
    print("[Parsing 시작]")
    start = time.time()
    asyncio.run(DaumNewsParser().run())
    end = time.time()
    print(f"Parsing 실행 시간: {end - start:.4f}초")
    print("\n===================================\n")


    print("\n===================================\n")
    print("[Splitting 시작]")
    start = time.time()
    splitter = DaumNewsSplitter()
    asyncio.run(DaumNewsSplitter().run())
    end = time.time()
    print(f"Splitting 실행 시간: {end - start:.4f}초")
    print("\n===================================\n")
