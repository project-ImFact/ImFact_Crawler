import boto3

class S3Utils:
    
    def __init__(self):
        self.s3 = boto3.client('s3')

        self.file_path = "news_curated.jsonl"
        self.bucket_name = "imfact-news"
        self.object_name = "curated/news_curated.jsonl"
        self.local_path = "downloaded_news_curated.jsonl"

    def upload_file(self):
        self.s3.upload_file(self.file_path, self.bucket_name, self.object_name)
        print(f"[업로드] {self.file_path} → s3://{self.bucket_name}/{self.object_name}")

    def download_file(self):
        self.s3.download_file(self.bucket_name, self.object_name, self.local_path)
        print(f"[다운로드] {self.local_path}")
