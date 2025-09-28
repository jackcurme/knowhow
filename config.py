import os
from typing import Dict, Any

class Config:
    # DeepSeek API Configuration
    DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "your-deepseek-api-key")
    DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"

    # Database Configuration
    DATABASE_PATH = "knowhow.db"

    # Cloud Storage Configuration
    # AWS S3
    AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "")
    AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")
    AWS_BUCKET_NAME = os.getenv("AWS_BUCKET_NAME", "knowhow-storage")
    AWS_REGION = os.getenv("AWS_REGION", "us-east-1")

    # Aliyun OSS
    OSS_ACCESS_KEY_ID = os.getenv("OSS_ACCESS_KEY_ID", "")
    OSS_ACCESS_KEY_SECRET = os.getenv("OSS_ACCESS_KEY_SECRET", "")
    OSS_BUCKET_NAME = os.getenv("OSS_BUCKET_NAME", "knowhow-storage")
    OSS_ENDPOINT = os.getenv("OSS_ENDPOINT", "oss-cn-hangzhou.aliyuncs.com")

    # Payment Configuration
    ALIPAY_APP_ID = os.getenv("ALIPAY_APP_ID", "")
    ALIPAY_PRIVATE_KEY = os.getenv("ALIPAY_PRIVATE_KEY", "")
    ALIPAY_PUBLIC_KEY = os.getenv("ALIPAY_PUBLIC_KEY", "")

    WECHAT_MCHID = os.getenv("WECHAT_MCHID", "")
    WECHAT_PRIVATE_KEY = os.getenv("WECHAT_PRIVATE_KEY", "")
    WECHAT_CERT_SERIAL_NO = os.getenv("WECHAT_CERT_SERIAL_NO", "")

    # Application Configuration
    SECRET_KEY = os.getenv("SECRET_KEY", "knowhow-secret-key-2025")
    APP_NAME = "knowhow"
    APP_NAME_CN = "侬好"

    # Subscription Plans
    SUBSCRIPTION_PLANS = {
        "weekly": {"price": 9.9, "duration_days": 7, "name": "周订阅"},
        "monthly": {"price": 26.6, "duration_days": 30, "name": "月订阅"}
    }

    # Free Trial Limits
    FREE_TRIAL_DAYS = 7
    FREE_TRIAL_CONVERSATIONS = 1
    FREE_TRIAL_FILE_UPLOADS = 5

    # File Upload Configuration
    MAX_FILE_SIZE_MB = 50
    ALLOWED_FILE_TYPES = {
        'txt': 'text/plain',
        'pdf': 'application/pdf',
        'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'doc': 'application/msword',
        'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'xls': 'application/vnd.ms-excel',
        'pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
        'ppt': 'application/vnd.ms-powerpoint',
        'png': 'image/png',
        'jpg': 'image/jpeg',
        'jpeg': 'image/jpeg',
        'csv': 'text/csv'
    }

    @classmethod
    def get_cloud_storage_config(cls) -> Dict[str, Any]:
        if cls.AWS_ACCESS_KEY_ID and cls.AWS_SECRET_ACCESS_KEY:
            return {
                "provider": "aws",
                "config": {
                    "access_key_id": cls.AWS_ACCESS_KEY_ID,
                    "secret_access_key": cls.AWS_SECRET_ACCESS_KEY,
                    "bucket_name": cls.AWS_BUCKET_NAME,
                    "region": cls.AWS_REGION
                }
            }
        elif cls.OSS_ACCESS_KEY_ID and cls.OSS_ACCESS_KEY_SECRET:
            return {
                "provider": "oss",
                "config": {
                    "access_key_id": cls.OSS_ACCESS_KEY_ID,
                    "access_key_secret": cls.OSS_ACCESS_KEY_SECRET,
                    "bucket_name": cls.OSS_BUCKET_NAME,
                    "endpoint": cls.OSS_ENDPOINT
                }
            }
        else:
            return {"provider": "local", "config": {}}