from daum_news_crawler import DaumNewsCrawler
from daum_news_parser import DaumNewsParser
import asyncio
import boto3
import json

s3 = boto3.client("s3")

def lambda_handler(event, context):
    crawler = DaumNewsCrawler()
    crawler.run()

    asyncio.run(DaumNewsParser().run())

    bucket_name = "imfact-news"
    object_key = "curated/news_curated.jsonl"
    
    temp_file = "/tmp/news_curated.jsonl"

    s3.upload_file(temp_file, bucket_name, object_key)
    
    return {
        "statusCode": 200,
        "body": json.dumps({
            "result": "uploaded",
            "bucket": bucket_name,
            "key": object_key
        })
    }
