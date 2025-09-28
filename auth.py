import hashlib
import uuid
from datetime import datetime, timedelta
from typing import Dict, Optional
from database import DatabaseManager

class AuthManager:
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager

    def register(self, username: str, email: str, password: str) -> str:
        """Register a new user"""
        # Validate inputs
        if not username or len(username) < 3:
            raise ValueError("用户名至少需要3个字符")

        if not email or "@" not in email:
            raise ValueError("请输入有效的邮箱地址")

        if not password or len(password) < 6:
            raise ValueError("密码至少需要6个字符")

        try:
            user_id = self.db.create_user(username, email, password)
            return user_id
        except Exception as e:
            if "UNIQUE constraint failed" in str(e):
                if "username" in str(e):
                    raise ValueError("用户名已存在")
                elif "email" in str(e):
                    raise ValueError("邮箱已被注册")
            raise ValueError(f"注册失败：{str(e)}")

    def authenticate(self, username: str, password: str) -> Optional[Dict]:
        """Authenticate user and return user data"""
        if not username or not password:
            return None

        user = self.db.authenticate_user(username, password)
        if user and user['is_active']:
            return user
        return None

    def is_subscription_active(self, user_id: str) -> bool:
        """Check if user's subscription is active"""
        return self.db.is_subscription_active(user_id)

    def get_subscription_status(self, user_id: str) -> Dict:
        """Get detailed subscription status"""
        user = self.db.authenticate_user_by_id(user_id)
        if not user:
            return {"active": False, "type": "none", "expires_at": None}

        subscription_active = self.is_subscription_active(user_id)
        return {
            "active": subscription_active,
            "type": user.get('subscription_type', 'trial'),
            "expires_at": user.get('subscription_expires_at')
        }

    def check_usage_limits(self, user_id: str) -> Dict:
        """Check usage limits for free trial users"""
        subscription_active = self.is_subscription_active(user_id)
        user_stats = self.db.get_user_usage_stats(user_id)

        if subscription_active:
            return {
                "can_create_conversation": True,
                "can_upload_files": True,
                "conversations_left": -1,  # Unlimited
                "files_left": -1  # Unlimited
            }
        else:
            # Free trial limits
            conversations_left = max(0, 1 - user_stats['conversation_count'])
            files_left = max(0, 5 - user_stats['file_count'])

            return {
                "can_create_conversation": conversations_left > 0,
                "can_upload_files": files_left > 0,
                "conversations_left": conversations_left,
                "files_left": files_left
            }

    @staticmethod
    def hash_password(password: str) -> str:
        """Hash password using SHA256"""
        return hashlib.sha256(password.encode()).hexdigest()

    @staticmethod
    def verify_password(password: str, password_hash: str) -> bool:
        """Verify password against hash"""
        return AuthManager.hash_password(password) == password_hash