from daum_news_crawler import DaumNewsCrawler
from daum_news_parser import DaumNewsParser
from s3_utils import S3Utils
import asyncio

if __name__ == "__main__":
    crawler = DaumNewsCrawler()
    crawler.run()

    asyncio.run(DaumNewsParser().run())

    s3_utils = S3Utils()
    s3_utils.upload_file()
    