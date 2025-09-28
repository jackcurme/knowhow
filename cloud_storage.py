import os
import uuid
from datetime import datetime
from typing import Dict, Optional, Any
import shutil

try:
    import boto3
    from botocore.exceptions import ClientError
except ImportError:
    boto3 = None
    ClientError = Exception

try:
    import oss2
except ImportError:
    oss2 = None

from config import Config

class CloudStorageManager:
    def __init__(self):
        self.config = Config.get_cloud_storage_config()
        self.provider = self.config["provider"]
        self.client = None
        self.bucket = None
        self.local_storage_path = "local_storage"

        # Initialize storage client
        if self.provider == "aws" and boto3:
            self._init_aws_client()
        elif self.provider == "oss" and oss2:
            self._init_oss_client()
        else:
            self._init_local_storage()

    def _init_aws_client(self):
        """Initialize AWS S3 client"""
        try:
            config = self.config["config"]
            self.client = boto3.client(
                's3',
                aws_access_key_id=config["access_key_id"],
                aws_secret_access_key=config["secret_access_key"],
                region_name=config["region"]
            )
            self.bucket_name = config["bucket_name"]

            # Check if bucket exists, create if not
            try:
                self.client.head_bucket(Bucket=self.bucket_name)
            except ClientError as e:
                if e.response['Error']['Code'] == '404':
                    self.client.create_bucket(
                        Bucket=self.bucket_name,
                        CreateBucketConfiguration={'LocationConstraint': config["region"]}
                    )
                    print(f"创建AWS S3存储桶：{self.bucket_name}")

            print(f"AWS S3客户端初始化成功，存储桶：{self.bucket_name}")

        except Exception as e:
            print(f"AWS S3客户端初始化失败：{str(e)}")
            self._init_local_storage()

    def _init_oss_client(self):
        """Initialize Aliyun OSS client"""
        try:
            config = self.config["config"]
            auth = oss2.Auth(config["access_key_id"], config["access_key_secret"])
            self.bucket = oss2.Bucket(auth, config["endpoint"], config["bucket_name"])
            self.bucket_name = config["bucket_name"]

            # Test connection
            try:
                list(self.bucket.list_objects(max_keys=1))
                print(f"阿里云OSS客户端初始化成功，存储桶：{self.bucket_name}")
            except Exception:
                # Try to create bucket
                self.bucket.create_bucket()
                print(f"创建阿里云OSS存储桶：{self.bucket_name}")

        except Exception as e:
            print(f"阿里云OSS客户端初始化失败：{str(e)}")
            self._init_local_storage()

    def _init_local_storage(self):
        """Initialize local storage as fallback"""
        self.provider = "local"
        if not os.path.exists(self.local_storage_path):
            os.makedirs(self.local_storage_path)
        print("使用本地存储")

    def upload_file(self, local_file_path: str, remote_filename: str = None) -> str:
        """Upload file to cloud storage"""
        if not remote_filename:
            remote_filename = f"{uuid.uuid4()}_{os.path.basename(local_file_path)}"

        # Add timestamp prefix for organization
        timestamp = datetime.now().strftime("%Y/%m/%d")
        remote_path = f"{timestamp}/{remote_filename}"

        try:
            if self.provider == "aws":
                return self._upload_to_aws(local_file_path, remote_path)
            elif self.provider == "oss":
                return self._upload_to_oss(local_file_path, remote_path)
            else:
                return self._upload_to_local(local_file_path, remote_path)

        except Exception as e:
            print(f"文件上传失败：{str(e)}")
            # Fallback to local storage
            return self._upload_to_local(local_file_path, remote_path)

    def _upload_to_aws(self, local_file_path: str, remote_path: str) -> str:
        """Upload file to AWS S3"""
        try:
            self.client.upload_file(local_file_path, self.bucket_name, remote_path)
            return f"s3://{self.bucket_name}/{remote_path}"
        except Exception as e:
            raise Exception(f"AWS S3上传失败：{str(e)}")

    def _upload_to_oss(self, local_file_path: str, remote_path: str) -> str:
        """Upload file to Aliyun OSS"""
        try:
            self.bucket.put_object_from_file(remote_path, local_file_path)
            return f"oss://{self.bucket_name}/{remote_path}"
        except Exception as e:
            raise Exception(f"阿里云OSS上传失败：{str(e)}")

    def _upload_to_local(self, local_file_path: str, remote_path: str) -> str:
        """Upload file to local storage"""
        try:
            # Create directory structure
            local_target_dir = os.path.join(self.local_storage_path, os.path.dirname(remote_path))
            if not os.path.exists(local_target_dir):
                os.makedirs(local_target_dir)

            local_target_path = os.path.join(self.local_storage_path, remote_path)
            shutil.copy2(local_file_path, local_target_path)
            return f"local://{remote_path}"
        except Exception as e:
            raise Exception(f"本地存储上传失败：{str(e)}")

    def download_file(self, cloud_path: str, local_file_path: str = None) -> str:
        """Download file from cloud storage"""
        if not local_file_path:
            local_file_path = f"temp_{uuid.uuid4()}_{os.path.basename(cloud_path)}"

        try:
            if cloud_path.startswith("s3://"):
                return self._download_from_aws(cloud_path, local_file_path)
            elif cloud_path.startswith("oss://"):
                return self._download_from_oss(cloud_path, local_file_path)
            elif cloud_path.startswith("local://"):
                return self._download_from_local(cloud_path, local_file_path)
            else:
                raise Exception("不支持的云存储路径格式")

        except Exception as e:
            print(f"文件下载失败：{str(e)}")
            raise e

    def _download_from_aws(self, cloud_path: str, local_file_path: str) -> str:
        """Download file from AWS S3"""
        try:
            # Parse S3 path: s3://bucket/key
            path_parts = cloud_path.replace("s3://", "").split("/", 1)
            bucket_name = path_parts[0]
            key = path_parts[1]

            self.client.download_file(bucket_name, key, local_file_path)
            return local_file_path
        except Exception as e:
            raise Exception(f"AWS S3下载失败：{str(e)}")

    def _download_from_oss(self, cloud_path: str, local_file_path: str) -> str:
        """Download file from Aliyun OSS"""
        try:
            # Parse OSS path: oss://bucket/key
            path_parts = cloud_path.replace("oss://", "").split("/", 1)
            bucket_name = path_parts[0]
            key = path_parts[1]

            self.bucket.get_object_to_file(key, local_file_path)
            return local_file_path
        except Exception as e:
            raise Exception(f"阿里云OSS下载失败：{str(e)}")

    def _download_from_local(self, cloud_path: str, local_file_path: str) -> str:
        """Download file from local storage"""
        try:
            # Parse local path: local://path
            source_path = os.path.join(self.local_storage_path, cloud_path.replace("local://", ""))
            shutil.copy2(source_path, local_file_path)
            return local_file_path
        except Exception as e:
            raise Exception(f"本地存储下载失败：{str(e)}")

    def delete_file(self, cloud_path: str) -> bool:
        """Delete file from cloud storage"""
        try:
            if cloud_path.startswith("s3://"):
                return self._delete_from_aws(cloud_path)
            elif cloud_path.startswith("oss://"):
                return self._delete_from_oss(cloud_path)
            elif cloud_path.startswith("local://"):
                return self._delete_from_local(cloud_path)
            else:
                return False

        except Exception as e:
            print(f"文件删除失败：{str(e)}")
            return False

    def _delete_from_aws(self, cloud_path: str) -> bool:
        """Delete file from AWS S3"""
        try:
            path_parts = cloud_path.replace("s3://", "").split("/", 1)
            bucket_name = path_parts[0]
            key = path_parts[1]

            self.client.delete_object(Bucket=bucket_name, Key=key)
            return True
        except Exception as e:
            print(f"AWS S3删除失败：{str(e)}")
            return False

    def _delete_from_oss(self, cloud_path: str) -> bool:
        """Delete file from Aliyun OSS"""
        try:
            path_parts = cloud_path.replace("oss://", "").split("/", 1)
            key = path_parts[1]

            self.bucket.delete_object(key)
            return True
        except Exception as e:
            print(f"阿里云OSS删除失败：{str(e)}")
            return False

    def _delete_from_local(self, cloud_path: str) -> bool:
        """Delete file from local storage"""
        try:
            file_path = os.path.join(self.local_storage_path, cloud_path.replace("local://", ""))
            if os.path.exists(file_path):
                os.remove(file_path)
            return True
        except Exception as e:
            print(f"本地存储删除失败：{str(e)}")
            return False

    def list_files(self, prefix: str = "") -> list:
        """List files in cloud storage"""
        try:
            if self.provider == "aws":
                return self._list_aws_files(prefix)
            elif self.provider == "oss":
                return self._list_oss_files(prefix)
            else:
                return self._list_local_files(prefix)

        except Exception as e:
            print(f"文件列表获取失败：{str(e)}")
            return []

    def _list_aws_files(self, prefix: str) -> list:
        """List files in AWS S3"""
        try:
            response = self.client.list_objects_v2(
                Bucket=self.bucket_name,
                Prefix=prefix
            )

            files = []
            if 'Contents' in response:
                for obj in response['Contents']:
                    files.append({
                        'key': obj['Key'],
                        'size': obj['Size'],
                        'last_modified': obj['LastModified'],
                        'cloud_path': f"s3://{self.bucket_name}/{obj['Key']}"
                    })

            return files
        except Exception as e:
            print(f"AWS S3文件列表获取失败：{str(e)}")
            return []

    def _list_oss_files(self, prefix: str) -> list:
        """List files in Aliyun OSS"""
        try:
            files = []
            for obj in oss2.ObjectIterator(self.bucket, prefix=prefix):
                files.append({
                    'key': obj.key,
                    'size': obj.size,
                    'last_modified': obj.last_modified,
                    'cloud_path': f"oss://{self.bucket_name}/{obj.key}"
                })

            return files
        except Exception as e:
            print(f"阿里云OSS文件列表获取失败：{str(e)}")
            return []

    def _list_local_files(self, prefix: str) -> list:
        """List files in local storage"""
        try:
            files = []
            search_path = os.path.join(self.local_storage_path, prefix)

            if os.path.exists(search_path):
                for root, dirs, filenames in os.walk(search_path):
                    for filename in filenames:
                        full_path = os.path.join(root, filename)
                        relative_path = os.path.relpath(full_path, self.local_storage_path)
                        stat = os.stat(full_path)

                        files.append({
                            'key': relative_path.replace('\\', '/'),
                            'size': stat.st_size,
                            'last_modified': datetime.fromtimestamp(stat.st_mtime),
                            'cloud_path': f"local://{relative_path.replace(chr(92), '/')}"
                        })

            return files
        except Exception as e:
            print(f"本地存储文件列表获取失败：{str(e)}")
            return []

    def get_file_url(self, cloud_path: str, expires_in: int = 3600) -> Optional[str]:
        """Get temporary access URL for file"""
        try:
            if cloud_path.startswith("s3://") and self.provider == "aws":
                path_parts = cloud_path.replace("s3://", "").split("/", 1)
                bucket_name = path_parts[0]
                key = path_parts[1]

                url = self.client.generate_presigned_url(
                    'get_object',
                    Params={'Bucket': bucket_name, 'Key': key},
                    ExpiresIn=expires_in
                )
                return url

            elif cloud_path.startswith("oss://") and self.provider == "oss":
                path_parts = cloud_path.replace("oss://", "").split("/", 1)
                key = path_parts[1]

                url = self.bucket.sign_url('GET', key, expires_in)
                return url

            elif cloud_path.startswith("local://"):
                # For local files, return the local path
                return cloud_path

            return None

        except Exception as e:
            print(f"生成文件访问URL失败：{str(e)}")
            return None

    def get_storage_stats(self) -> Dict[str, Any]:
        """Get storage statistics"""
        try:
            if self.provider == "aws":
                # AWS S3 stats
                files = self._list_aws_files("")
                total_size = sum(f['size'] for f in files)
                return {
                    "provider": "AWS S3",
                    "bucket": self.bucket_name,
                    "file_count": len(files),
                    "total_size": total_size,
                    "status": "connected"
                }

            elif self.provider == "oss":
                # Aliyun OSS stats
                files = self._list_oss_files("")
                total_size = sum(f['size'] for f in files)
                return {
                    "provider": "阿里云OSS",
                    "bucket": self.bucket_name,
                    "file_count": len(files),
                    "total_size": total_size,
                    "status": "connected"
                }

            else:
                # Local storage stats
                files = self._list_local_files("")
                total_size = sum(f['size'] for f in files)
                return {
                    "provider": "本地存储",
                    "path": self.local_storage_path,
                    "file_count": len(files),
                    "total_size": total_size,
                    "status": "active"
                }

        except Exception as e:
            return {
                "provider": self.provider,
                "status": "error",
                "error": str(e)
            }

    def health_check(self) -> Dict[str, Any]:
        """Check cloud storage health"""
        try:
            if self.provider == "aws":
                # Test AWS connection
                self.client.head_bucket(Bucket=self.bucket_name)
                return {"status": "healthy", "provider": "AWS S3"}

            elif self.provider == "oss":
                # Test OSS connection
                list(self.bucket.list_objects(max_keys=1))
                return {"status": "healthy", "provider": "阿里云OSS"}

            else:
                # Test local storage
                if os.path.exists(self.local_storage_path):
                    return {"status": "healthy", "provider": "本地存储"}
                else:
                    return {"status": "unhealthy", "provider": "本地存储", "error": "存储目录不存在"}

        except Exception as e:
            return {
                "status": "unhealthy",
                "provider": self.provider,
                "error": str(e)
            }