import os
import urllib.request

import boto3
from botocore.config import Config

bucket = os.environ["S3_BUCKET"]

client = boto3.client(
    "s3",
    endpoint_url="http://127.0.0.1:8333",  # le script tourne sur ta machine, pas dans Docker
    aws_access_key_id=os.environ["S3_ACCESS_KEY"],
    aws_secret_access_key=os.environ["S3_SECRET_KEY"],
    region_name="us-east-1",
    config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
)

# 1. Envoyer un petit fichier
client.put_object(Bucket=bucket, Key="check/hello.txt", Body=b"bonjour")

# 2. Fabriquer un lien valable 60 secondes
url = client.generate_presigned_url(
    "get_object",  # nom de l'opération boto3 qui LIT un objet
    Params={"Bucket": bucket, "Key": "check/hello.txt"},
    ExpiresIn=60,
)
print(url)

# 3. Télécharger SANS identifiants, comme le ferait un navigateur
with urllib.request.urlopen(url) as response:
    print(response.status, response.read())
