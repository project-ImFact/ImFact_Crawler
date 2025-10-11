import boto3

s3 = boto3.client('s3')

file_path = "news_curated.jsonl"
bucket_name = "imfact-news"
object_name = "curated/news_curated.jsonl"
local_path = "downloaded_news_curated.jsonl"

s3.upload_file(file_path, bucket_name, object_name)
print(f"[업로드] {file_path} → s3://{bucket_name}/{object_name}")

s3.download_file(bucket_name, object_name, "downloaded_news_curated.jsonl")
print(f"[다운로드] {local_path}")