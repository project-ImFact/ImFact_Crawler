from daum_news_crawler import DaumNewsCrawler
from daum_news_parser import DaumNewsParser
import asyncio

if __name__ == "__main__":
    crawler = DaumNewsCrawler()
    crawler.run()

    asyncio.run(DaumNewsParser().run())
