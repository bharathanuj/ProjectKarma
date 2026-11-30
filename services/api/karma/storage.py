from pathlib import Path
import boto3
from botocore.config import Config
from .config import settings

def client():
    config = None
    if settings.s3_region:
        config = Config(
            region_name=settings.s3_region,
            signature_version='s3v4',
            s3={'addressing_style': 'path'},
            request_checksum_calculation='when_required',
            response_checksum_validation='when_required',
        )
    return boto3.client(
        's3', endpoint_url=settings.s3_endpoint,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        config=config,
    )
def path(key):
    root=Path(settings.storage_dir).resolve(); p=(root/key).resolve()
    if root not in p.parents: raise ValueError('Invalid object key')
    return p
def put(key,data):
    if settings.storage_mode=='local':
        p=path(key); p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    else: client().put_object(Bucket=settings.s3_bucket,Key=key,Body=data)
def get(key):
    if settings.storage_mode=='local': return path(key).read_bytes()
    return client().get_object(Bucket=settings.s3_bucket,Key=key)['Body'].read()
def initialize():
    if settings.storage_mode=='local': Path(settings.storage_dir).mkdir(parents=True,exist_ok=True); return
    c=client()
    try: c.head_bucket(Bucket=settings.s3_bucket)
    except c.exceptions.ClientError as exc:
        if exc.response['Error']['Code'] not in ['404','NoSuchBucket']: raise
        c.create_bucket(Bucket=settings.s3_bucket)
