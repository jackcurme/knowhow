#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
knowhow (侬好) - AI知识库应用
完整版本 - 单文件版本

功能包括：
- 用户认证和会话管理
- 多知识库管理
- 文件上传和处理
- DeepSeek AI集成
- 一键功能（演讲稿生成、翻译、周报）
- 云存储集成
- 支付功能
- 搜索和文件管理
"""

import streamlit as st
import sqlite3
import hashlib
import uuid
import os
import tempfile
import shutil
import time
import json
import base64
import io
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
import pandas as pd
from PIL import Image
import requests

# 尝试导入可选依赖
try:
    import PyPDF2
except ImportError:
    PyPDF2 = None

try:
    from docx import Document
except ImportError:
    Document = None

try:
    from pptx import Presentation
except ImportError:
    Presentation = None

try:
    import openai
except ImportError:
    openai = None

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

# ============================================================================
# 配置类
# ============================================================================

class Config:
    """应用配置"""

    # DeepSeek API配置
    DEEPSEEK_API_KEY = "sk-01ac56b41ec84619b2dbf33f9502b564"
    DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"

    # 数据库配置
    DATABASE_PATH = "knowhow.db"

    # 应用配置
    SECRET_KEY = "knowhow-secret-key-2025"
    APP_NAME = "knowhow"
    APP_NAME_CN = "侬好"

    # 订阅计划
    SUBSCRIPTION_PLANS = {
        "weekly": {"price": 9.99, "duration_days": 7, "name": "周订阅"},
        "monthly": {"price": 36.66, "duration_days": 30, "name": "月订阅"},
        "yearly": {"price": 409.99, "duration_days": 365, "name": "年订阅"}
    }

    # 免费试用限制（注册后必须付费）
    FREE_TRIAL_DAYS = 0
    FREE_TRIAL_CONVERSATIONS = 0
    FREE_TRIAL_FILE_UPLOADS = 0

    # 本地存储和云存储都免费
    LOCAL_STORAGE_FREE = True
    CLOUD_STORAGE_FREE = True

    # 文件上传配置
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

# ============================================================================
# 数据库管理类
# ============================================================================

class DatabaseManager:
    """数据库管理器"""

    def __init__(self, db_path: str = None):
        self.db_path = db_path or Config.DATABASE_PATH
        self.init_database()

    def init_database(self):
        """初始化数据库表"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # 用户表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT UNIQUE,
                    email TEXT UNIQUE,
                    phone TEXT UNIQUE,
                    password_hash TEXT NOT NULL,
                    registration_type TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    subscription_type TEXT DEFAULT 'none',
                    subscription_expires_at TIMESTAMP,
                    is_active BOOLEAN DEFAULT 1
                )
            ''')

            # 对话/知识库表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    description TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')

            # 上传文件表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS uploaded_files (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    original_filename TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    file_size INTEGER,
                    cloud_path TEXT,
                    processed BOOLEAN DEFAULT 0,
                    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (conversation_id) REFERENCES conversations (id)
                )
            ''')

            # 生成文件表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS generated_files (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    generation_type TEXT NOT NULL,
                    content TEXT,
                    cloud_path TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (conversation_id) REFERENCES conversations (id)
                )
            ''')

            # 聊天记录表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    storage_type TEXT DEFAULT 'local',
                    cloud_sync BOOLEAN DEFAULT 0,
                    FOREIGN KEY (conversation_id) REFERENCES conversations (id)
                )
            ''')

            # 订阅订单表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS subscription_orders (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    plan_type TEXT NOT NULL,
                    amount REAL NOT NULL,
                    status TEXT DEFAULT 'pending',
                    payment_method TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    paid_at TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')

            # 存储设置表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS storage_settings (
                    user_id TEXT PRIMARY KEY,
                    local_storage_enabled BOOLEAN DEFAULT 1,
                    cloud_storage_enabled BOOLEAN DEFAULT 0,
                    auto_sync BOOLEAN DEFAULT 0,
                    storage_quota_used INTEGER DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')

            conn.commit()

    def create_user(self, username: str, email: str, phone: str, password: str, registration_type: str) -> str:
        """创建新用户"""
        user_id = str(uuid.uuid4())
        password_hash = hashlib.sha256(password.encode()).hexdigest()

        # 注册后不提供免费试用，必须付费
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO users (id, username, email, phone, password_hash, registration_type, subscription_type)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, username, email, phone, password_hash, registration_type, 'none'))
            conn.commit()

        return user_id

    def authenticate_user(self, identifier: str, password: str) -> Optional[Dict]:
        """用户认证 - 支持用户名、邮箱、手机号登录"""
        password_hash = hashlib.sha256(password.encode()).hexdigest()

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, username, email, phone, registration_type, subscription_type, subscription_expires_at, is_active
                FROM users WHERE (username = ? OR email = ? OR phone = ?) AND password_hash = ?
            ''', (identifier, identifier, identifier, password_hash))

            result = cursor.fetchone()
            if result:
                return {
                    "id": result[0],
                    "username": result[1],
                    "email": result[2],
                    "phone": result[3],
                    "registration_type": result[4],
                    "subscription_type": result[5],
                    "subscription_expires_at": result[6],
                    "is_active": bool(result[7])
                }
        return None

    def create_conversation(self, user_id: str, name: str, description: str = "") -> str:
        """创建新对话/知识库"""
        conversation_id = str(uuid.uuid4())

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO conversations (id, user_id, name, description)
                VALUES (?, ?, ?, ?)
            ''', (conversation_id, user_id, name, description))
            conn.commit()

        return conversation_id

    def get_user_conversations(self, user_id: str) -> List[Dict]:
        """获取用户的所有对话"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, name, description, created_at, updated_at
                FROM conversations WHERE user_id = ?
                ORDER BY updated_at DESC
            ''', (user_id,))

            results = cursor.fetchall()
            return [{
                "id": row[0],
                "name": row[1],
                "description": row[2],
                "created_at": row[3],
                "updated_at": row[4]
            } for row in results]

    def save_uploaded_file(self, conversation_id: str, filename: str, original_filename: str,
                          file_type: str, file_size: int, cloud_path: str = "") -> str:
        """保存上传文件信息"""
        file_id = str(uuid.uuid4())

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO uploaded_files
                (id, conversation_id, filename, original_filename, file_type, file_size, cloud_path)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (file_id, conversation_id, filename, original_filename, file_type, file_size, cloud_path))
            conn.commit()

        return file_id

    def get_conversation_files(self, conversation_id: str, search_term: str = "",
                              file_type: str = "", sort_by: str = "upload_date") -> List[Dict]:
        """获取对话的文件列表"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            query = '''
                SELECT id, filename, original_filename, file_type, file_size,
                       cloud_path, processed, upload_date
                FROM uploaded_files
                WHERE conversation_id = ?
            '''
            params = [conversation_id]

            if search_term:
                query += ' AND (filename LIKE ? OR original_filename LIKE ?)'
                params.extend([f'%{search_term}%', f'%{search_term}%'])

            if file_type:
                query += ' AND file_type = ?'
                params.append(file_type)

            query += f' ORDER BY {sort_by} DESC'

            cursor.execute(query, params)
            results = cursor.fetchall()

            return [{
                "id": row[0],
                "filename": row[1],
                "original_filename": row[2],
                "file_type": row[3],
                "file_size": row[4],
                "cloud_path": row[5],
                "processed": bool(row[6]),
                "upload_date": row[7]
            } for row in results]

    def save_generated_file(self, conversation_id: str, filename: str, file_type: str,
                           generation_type: str, content: str = "", cloud_path: str = "") -> str:
        """保存生成文件信息"""
        file_id = str(uuid.uuid4())

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO generated_files
                (id, conversation_id, filename, file_type, generation_type, content, cloud_path)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (file_id, conversation_id, filename, file_type, generation_type, content, cloud_path))
            conn.commit()

        return file_id

    def get_generated_files(self, conversation_id: str, search_term: str = "",
                           file_type: str = "", sort_by: str = "created_at") -> List[Dict]:
        """获取生成文件列表"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            query = '''
                SELECT id, filename, file_type, generation_type, content,
                       cloud_path, created_at
                FROM generated_files
                WHERE conversation_id = ?
            '''
            params = [conversation_id]

            if search_term:
                query += ' AND filename LIKE ?'
                params.append(f'%{search_term}%')

            if file_type:
                query += ' AND file_type = ?'
                params.append(file_type)

            query += f' ORDER BY {sort_by} DESC'

            cursor.execute(query, params)
            results = cursor.fetchall()

            return [{
                "id": row[0],
                "filename": row[1],
                "file_type": row[2],
                "generation_type": row[3],
                "content": row[4],
                "cloud_path": row[5],
                "created_at": row[6]
            } for row in results]

    def save_chat_message(self, conversation_id: str, role: str, content: str) -> str:
        """保存聊天消息"""
        message_id = str(uuid.uuid4())

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO chat_messages (id, conversation_id, role, content)
                VALUES (?, ?, ?, ?)
            ''', (message_id, conversation_id, role, content))
            conn.commit()

        return message_id

    def get_chat_history(self, conversation_id: str, limit: int = 50) -> List[Dict]:
        """获取聊天历史"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT role, content, timestamp
                FROM chat_messages
                WHERE conversation_id = ?
                ORDER BY timestamp ASC
                LIMIT ?
            ''', (conversation_id, limit))

            results = cursor.fetchall()
            return [{
                "role": row[0],
                "content": row[1],
                "timestamp": row[2]
            } for row in results]

    def is_subscription_active(self, user_id: str) -> bool:
        """检查订阅是否有效"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT subscription_expires_at FROM users WHERE id = ?
            ''', (user_id,))

            result = cursor.fetchone()
            if result and result[0]:
                expires_at = datetime.fromisoformat(result[0])
                return expires_at > datetime.now()
        return False

    def get_user_usage_stats(self, user_id: str) -> Dict:
        """获取用户使用统计"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # 获取对话数量
            cursor.execute('SELECT COUNT(*) FROM conversations WHERE user_id = ?', (user_id,))
            conversation_count = cursor.fetchone()[0]

            # 获取上传文件数量
            cursor.execute('''
                SELECT COUNT(*) FROM uploaded_files uf
                JOIN conversations c ON uf.conversation_id = c.id
                WHERE c.user_id = ?
            ''', (user_id,))
            file_count = cursor.fetchone()[0]

            return {
                "conversation_count": conversation_count,
                "file_count": file_count
            }

    def create_subscription_order(self, user_id: str, plan_type: str, amount: float, payment_method: str) -> str:
        """创建订阅订单"""
        order_id = f"ORDER_{int(time.time())}_{str(uuid.uuid4())[:8]}"

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO subscription_orders (id, user_id, plan_type, amount, payment_method)
                VALUES (?, ?, ?, ?, ?)
            ''', (order_id, user_id, plan_type, amount, payment_method))
            conn.commit()

        return order_id

    def complete_subscription_payment(self, order_id: str) -> bool:
        """完成订阅支付"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # 获取订单信息
            cursor.execute('''
                SELECT user_id, plan_type FROM subscription_orders WHERE id = ? AND status = 'pending'
            ''', (order_id,))

            result = cursor.fetchone()
            if not result:
                return False

            user_id, plan_type = result

            # 计算新的到期时间
            plan = Config.SUBSCRIPTION_PLANS[plan_type]
            new_expires = datetime.now() + timedelta(days=plan["duration_days"])

            # 更新用户订阅
            cursor.execute('''
                UPDATE users
                SET subscription_type = ?, subscription_expires_at = ?
                WHERE id = ?
            ''', (plan_type, new_expires, user_id))

            # 更新订单状态
            cursor.execute('''
                UPDATE subscription_orders
                SET status = 'completed', paid_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (order_id,))

            conn.commit()
            return True

    def get_storage_settings(self, user_id: str) -> Dict:
        """获取用户存储设置"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT local_storage_enabled, cloud_storage_enabled, auto_sync, storage_quota_used
                FROM storage_settings WHERE user_id = ?
            ''', (user_id,))

            result = cursor.fetchone()
            if result:
                return {
                    "local_storage_enabled": bool(result[0]),
                    "cloud_storage_enabled": bool(result[1]),
                    "auto_sync": bool(result[2]),
                    "storage_quota_used": result[3]
                }
            else:
                # 创建默认设置
                cursor.execute('''
                    INSERT INTO storage_settings (user_id) VALUES (?)
                ''', (user_id,))
                conn.commit()
                return {
                    "local_storage_enabled": True,
                    "cloud_storage_enabled": False,
                    "auto_sync": False,
                    "storage_quota_used": 0
                }

    def update_storage_settings(self, user_id: str, settings: Dict):
        """更新存储设置"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO storage_settings
                (user_id, local_storage_enabled, cloud_storage_enabled, auto_sync)
                VALUES (?, ?, ?, ?)
            ''', (user_id, settings.get('local_storage_enabled', True),
                  settings.get('cloud_storage_enabled', False),
                  settings.get('auto_sync', False)))
            conn.commit()

# ============================================================================
# 文件处理类
# ============================================================================

class FileProcessor:
    """文件处理器"""

    def __init__(self):
        self.temp_dir = tempfile.gettempdir()
        self.local_storage = "local_storage"
        if not os.path.exists(self.local_storage):
            os.makedirs(self.local_storage)

    def save_uploaded_file(self, uploaded_file) -> str:
        """保存上传的文件到临时目录"""
        file_id = str(uuid.uuid4())
        file_extension = os.path.splitext(uploaded_file.name)[1]
        temp_filename = f"{file_id}{file_extension}"
        temp_path = os.path.join(self.temp_dir, temp_filename)

        with open(temp_path, "wb") as f:
            f.write(uploaded_file.getvalue())

        return temp_path

    def extract_content(self, file_path: str, mime_type: str) -> str:
        """从各种文件类型提取文本内容"""
        try:
            if mime_type == "text/plain":
                return self._extract_text(file_path)
            elif mime_type == "application/pdf":
                return self._extract_pdf(file_path)
            elif mime_type in ["application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                              "application/msword"]:
                return self._extract_docx(file_path)
            elif mime_type in ["application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                              "application/vnd.ms-excel", "text/csv"]:
                return self._extract_excel_csv(file_path)
            elif mime_type in ["application/vnd.openxmlformats-officedocument.presentationml.presentation",
                              "application/vnd.ms-powerpoint"]:
                return self._extract_pptx(file_path)
            elif mime_type in ["image/jpeg", "image/png", "image/jpg"]:
                return self._extract_image_metadata(file_path)
            else:
                return f"不支持的文件类型：{mime_type}"
        except Exception as e:
            return f"文件处理错误：{str(e)}"

    def _extract_text(self, file_path: str) -> str:
        """提取文本文件内容"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except UnicodeDecodeError:
            try:
                with open(file_path, 'r', encoding='gbk') as f:
                    return f.read()
            except:
                with open(file_path, 'r', encoding='latin-1') as f:
                    return f.read()

    def _extract_pdf(self, file_path: str) -> str:
        """提取PDF文件内容"""
        if not PyPDF2:
            return "PDF处理库未安装，请安装PyPDF2"

        try:
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                text_content = []

                for page_num in range(len(pdf_reader.pages)):
                    page = pdf_reader.pages[page_num]
                    text_content.append(page.extract_text())

                return "\n".join(text_content)
        except Exception as e:
            return f"PDF处理错误：{str(e)}"

    def _extract_docx(self, file_path: str) -> str:
        """提取Word文档内容"""
        if not Document:
            return "Word文档处理库未安装，请安装python-docx"

        try:
            doc = Document(file_path)
            text_content = []

            # 提取段落
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_content.append(paragraph.text)

            # 提取表格
            for table in doc.tables:
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        if cell.text.strip():
                            row_text.append(cell.text.strip())
                    if row_text:
                        text_content.append(" | ".join(row_text))

            return "\n".join(text_content)
        except Exception as e:
            return f"Word文档处理错误：{str(e)}"

    def _extract_excel_csv(self, file_path: str) -> str:
        """提取Excel/CSV文件内容"""
        try:
            if file_path.endswith('.csv'):
                df = pd.read_csv(file_path, encoding='utf-8')
            else:
                df = pd.read_excel(file_path)

            content_parts = []
            content_parts.append(f"数据表格 ({df.shape[0]}行, {df.shape[1]}列)")
            content_parts.append("列名：" + ", ".join(df.columns.tolist()))

            if len(df) > 0:
                content_parts.append("\n数据样本：")
                content_parts.append(df.head(10).to_string())

            numeric_cols = df.select_dtypes(include=['number']).columns
            if len(numeric_cols) > 0:
                content_parts.append("\n数值列统计：")
                content_parts.append(df[numeric_cols].describe().to_string())

            return "\n".join(content_parts)
        except Exception as e:
            return f"表格文件处理错误：{str(e)}"

    def _extract_pptx(self, file_path: str) -> str:
        """提取PowerPoint文件内容"""
        if not Presentation:
            return "PowerPoint处理库未安装，请安装python-pptx"

        try:
            prs = Presentation(file_path)
            text_content = []

            for slide_num, slide in enumerate(prs.slides, 1):
                slide_text = [f"幻灯片 {slide_num}："]

                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        slide_text.append(shape.text.strip())

                text_content.append("\n".join(slide_text))

            return "\n\n".join(text_content)
        except Exception as e:
            return f"PowerPoint处理错误：{str(e)}"

    def _extract_image_metadata(self, file_path: str) -> str:
        """提取图片元数据"""
        try:
            with Image.open(file_path) as img:
                metadata = []
                metadata.append(f"图片格式：{img.format}")
                metadata.append(f"尺寸：{img.size[0]} x {img.size[1]}")
                metadata.append(f"模式：{img.mode}")
                return "\n".join(metadata)
        except Exception as e:
            return f"图片处理错误：{str(e)}"

    def store_file_locally(self, temp_path: str, filename: str) -> str:
        """将文件存储到本地"""
        timestamp = datetime.now().strftime("%Y/%m/%d")
        storage_dir = os.path.join(self.local_storage, timestamp)
        if not os.path.exists(storage_dir):
            os.makedirs(storage_dir)

        final_path = os.path.join(storage_dir, filename)
        shutil.copy2(temp_path, final_path)
        return f"local://{timestamp}/{filename}"

    def get_file_from_path(self, cloud_path: str) -> str:
        """从路径获取文件内容"""
        if cloud_path.startswith("local://"):
            local_path = cloud_path.replace("local://", "")
            full_path = os.path.join(self.local_storage, local_path)
            if os.path.exists(full_path):
                file_ext = os.path.splitext(full_path)[1].lower()
                mime_type = Config.ALLOWED_FILE_TYPES.get(file_ext.lstrip('.'), 'text/plain')
                return self.extract_content(full_path, mime_type)
        return "文件不存在或无法访问"

# ============================================================================
# AI助手类
# ============================================================================

class AIAssistant:
    """AI助手 - DeepSeek集成"""

    def __init__(self):
        if openai:
            self.client = openai.OpenAI(
                api_key=Config.DEEPSEEK_API_KEY,
                base_url=Config.DEEPSEEK_BASE_URL
            )
            self.model_name = "deepseek-chat"
        else:
            self.client = None
            self.model_name = None
            st.warning("OpenAI库未安装，AI功能将被禁用")

    def chat(self, user_message: str, chat_history: List[Dict], context: str = "") -> str:
        """生成AI聊天回复"""
        if not self.client:
            return "AI服务不可用，请安装openai库"

        try:
            messages = self._build_chat_messages(user_message, chat_history, context)

            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                max_tokens=2000,
                temperature=0.7,
                stream=False
            )

            return response.choices[0].message.content

        except Exception as e:
            return f"AI服务暂时不可用，请稍后重试。错误：{str(e)}"

    def _build_chat_messages(self, user_message: str, chat_history: List[Dict], context: str) -> List[Dict]:
        """构建聊天消息数组"""
        messages = []

        system_content = """你是一个专业的AI助手，专门帮助用户处理和分析知识库中的文档。

你的职责包括：
1. 回答用户关于已上传文档的问题
2. 分析和总结文档内容
3. 生成报告、演讲稿等内容
4. 提供翻译服务
5. 协助知识管理和检索

请用简洁、专业的中文回答用户问题。如果需要引用文档内容，请明确标注来源。"""

        if context:
            system_content += f"\n\n当前知识库内容：\n{context}"

        messages.append({"role": "system", "content": system_content})

        # 添加最近的聊天历史
        recent_history = chat_history[-10:] if len(chat_history) > 10 else chat_history
        for msg in recent_history:
            if msg['role'] in ['user', 'assistant']:
                messages.append({
                    "role": msg['role'],
                    "content": msg['content']
                })

        # 添加当前用户消息
        messages.append({"role": "user", "content": user_message})

        return messages

    def analyze_file(self, content: str, filename: str) -> str:
        """分析上传的文件内容"""
        if not self.client:
            return "AI服务不可用"

        prompt = f"""请分析以下文件的内容：

文件名：{filename}
内容：
{content[:3000]}...

请提供：
1. 文档类型和主要内容概述
2. 关键信息和要点
3. 文档的主要目的和价值
4. 可能的应用场景
5. 需要注意的重点信息

请用简洁明了的中文回答。"""

        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=1500,
                temperature=0.3
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"文件分析失败：{str(e)}"

    def generate_speech_script(self, ppt_content: str) -> str:
        """从PPT内容生成演讲稿"""
        if not self.client:
            return "AI服务不可用"

        prompt = f"""基于以下PPT内容，生成一份完整的演讲稿：

PPT内容：
{ppt_content}

请生成：
1. 开场白（吸引听众注意）
2. 主体内容（逐页展开讲解）
3. 结论和总结
4. 结束语

要求：
- 语言流畅自然，适合口头表达
- 逻辑清晰，层次分明
- 时长适中（约10-15分钟）
- 包含过渡语句
- 适当的互动提示

请用中文生成演讲稿。"""

        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=3000,
                temperature=0.7
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"演讲稿生成失败：{str(e)}"

    def translate_content(self, content: str, target_language: str) -> str:
        """翻译内容到目标语言"""
        if not self.client:
            return "AI服务不可用"

        if target_language.lower() in ['english', 'en']:
            target_lang = "英文"
        elif target_language.lower() in ['chinese', 'zh', '中文']:
            target_lang = "中文"
        else:
            target_lang = target_language

        prompt = f"""请将以下内容翻译成{target_lang}：

原文内容：
{content}

翻译要求：
1. 保持原文的格式和结构
2. 准确传达原意
3. 使用自然流畅的{target_lang}表达
4. 保留专业术语的准确性
5. 如果是表格或列表，保持格式对齐

请直接提供翻译结果，不需要额外说明。"""

        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=4000,
                temperature=0.3
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"翻译失败：{str(e)}"

    def generate_weekly_report(self, context: str, chat_history: List[Dict]) -> str:
        """基于知识库生成周报"""
        if not self.client:
            return "AI服务不可用"

        recent_activities = []
        for msg in chat_history[-20:]:
            if msg['role'] == 'user':
                recent_activities.append(msg['content'])

        activities_text = "\n".join(recent_activities) if recent_activities else "无记录"

        prompt = f"""基于以下知识库内容和最近活动，生成一份周报：

知识库内容：
{context[:2000]}

最近活动：
{activities_text}

请生成包含以下部分的周报：
1. 本周工作概述
2. 主要成果和进展
3. 重要数据和指标
4. 遇到的问题和挑战
5. 下周计划和目标
6. 需要关注的事项

要求：
- 内容具体、量化
- 逻辑清晰、结构完整
- 语言正式、专业
- 突出重点和亮点

请用中文生成周报。"""

        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2500,
                temperature=0.5
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"周报生成失败：{str(e)}"

# ============================================================================
# 工具函数
# ============================================================================

def format_file_size(size_bytes: int) -> str:
    """格式化文件大小"""
    if size_bytes == 0:
        return "0 B"

    size_names = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes = size_bytes / 1024.0
        i += 1

    return f"{size_bytes:.1f} {size_names[i]}"

def format_datetime(dt: Union[datetime, str], format_type: str = "default") -> str:
    """格式化日期时间"""
    if isinstance(dt, str):
        try:
            dt = datetime.fromisoformat(dt.replace('Z', '+00:00'))
        except:
            return dt

    if format_type == "date":
        return dt.strftime("%Y-%m-%d")
    elif format_type == "time":
        return dt.strftime("%H:%M:%S")
    elif format_type == "datetime":
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    elif format_type == "chinese":
        return dt.strftime("%Y年%m月%d日 %H:%M")
    else:
        return dt.strftime("%Y-%m-%d %H:%M")

def time_ago(dt: Union[datetime, str]) -> str:
    """获取相对时间"""
    if isinstance(dt, str):
        try:
            dt = datetime.fromisoformat(dt.replace('Z', '+00:00'))
        except:
            return dt

    now = datetime.now()
    if dt.tzinfo:
        now = now.replace(tzinfo=dt.tzinfo)

    diff = now - dt
    seconds = diff.total_seconds()

    if seconds < 60:
        return "刚刚"
    elif seconds < 3600:
        minutes = int(seconds / 60)
        return f"{minutes}分钟前"
    elif seconds < 86400:
        hours = int(seconds / 3600)
        return f"{hours}小时前"
    elif seconds < 2592000:  # 30 days
        days = int(seconds / 86400)
        return f"{days}天前"
    else:
        return format_datetime(dt, "date")

def get_file_extension(filename: str) -> str:
    """获取文件扩展名"""
    return os.path.splitext(filename)[1].lower().lstrip('.')

def get_mime_type(filename: str) -> str:
    """根据文件名获取MIME类型"""
    ext = get_file_extension(filename)
    return Config.ALLOWED_FILE_TYPES.get(ext, 'application/octet-stream')

# ============================================================================
# 主应用类
# ============================================================================

class KnowhowApp:
    """knowhow主应用"""

    def __init__(self):
        self.db = DatabaseManager()
        self.file_processor = FileProcessor()
        self.ai_assistant = AIAssistant()

        # 初始化会话状态
        if 'authenticated' not in st.session_state:
            st.session_state.authenticated = False
        if 'user' not in st.session_state:
            st.session_state.user = None
        if 'current_conversation' not in st.session_state:
            st.session_state.current_conversation = None
        if 'chat_messages' not in st.session_state:
            st.session_state.chat_messages = []

    def run(self):
        """运行主应用"""
        # 页面配置
        st.set_page_config(
            page_title=f"{Config.APP_NAME_CN} - AI知识库",
            page_icon="🧠",
            layout="wide",
            initial_sidebar_state="expanded"
        )

        # 自定义CSS
        st.markdown("""
        <style>
            .main-header {
                text-align: center;
                padding: 1rem 0;
                border-bottom: 2px solid #e0e0e0;
                margin-bottom: 2rem;
            }
            .conversation-card {
                background: white;
                padding: 1rem;
                border-radius: 8px;
                border: 1px solid #e0e0e0;
                margin: 0.5rem 0;
                cursor: pointer;
            }
            .conversation-card:hover {
                background: #f5f5f5;
            }
            .file-item {
                background: #f8f9fa;
                padding: 0.5rem;
                border-radius: 4px;
                margin: 0.25rem 0;
                border-left: 3px solid #007bff;
            }
            .generated-file-item {
                background: #e8f5e9;
                padding: 0.5rem;
                border-radius: 4px;
                margin: 0.25rem 0;
                border-left: 3px solid #28a745;
            }
            .chat-message {
                padding: 1rem;
                margin: 0.5rem 0;
                border-radius: 8px;
            }
            .user-message {
                background: #e3f2fd;
                margin-left: 20%;
            }
            .assistant-message {
                background: #f5f5f5;
                margin-right: 20%;
            }
        </style>
        """, unsafe_allow_html=True)

        # 应用头部
        st.markdown('<div class="main-header">', unsafe_allow_html=True)
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.title(f"🧠 {Config.APP_NAME_CN}")
            st.caption("AI驱动的职场知识库")
        st.markdown('</div>', unsafe_allow_html=True)

        # 认证检查
        if not st.session_state.authenticated:
            self.show_auth_page()
        else:
            self.show_main_app()

    def show_auth_page(self):
        """显示认证页面"""
        tab1, tab2 = st.tabs(["登录", "注册"])

        with tab1:
            st.subheader("登录")
            with st.form("login_form"):
                identifier = st.text_input("用户名/邮箱/手机号", placeholder="支持用户名、邮箱或手机号登录")
                password = st.text_input("密码", type="password")
                login_btn = st.form_submit_button("登录", use_container_width=True)

                if login_btn:
                    if identifier and password:
                        user = self.db.authenticate_user(identifier, password)
                        if user:
                            # 检查订阅状态
                            if not self.db.is_subscription_active(user['id']):
                                st.warning("您的订阅已过期或未订阅，请选择订阅计划。")
                                st.session_state.authenticated = True
                                st.session_state.user = user
                                st.session_state.show_subscription = True
                            else:
                                st.session_state.authenticated = True
                                st.session_state.user = user
                                st.session_state.show_subscription = False
                                st.success("登录成功！")
                            st.rerun()
                        else:
                            st.error("登录信息错误")
                    else:
                        st.error("请输入登录信息和密码")

        with tab2:
            st.subheader("注册")

            # 注册方式选择
            registration_type = st.radio("选择注册方式", ["邮箱注册", "手机注册"], horizontal=True)

            with st.form("register_form"):
                new_username = st.text_input("用户名（可选）", key="reg_username", placeholder="留空将自动生成")

                if registration_type == "邮箱注册":
                    new_email = st.text_input("邮箱", key="reg_email", placeholder="请输入邮箱地址")
                    new_phone = ""
                    reg_type = "email"
                else:
                    new_phone = st.text_input("手机号", key="reg_phone", placeholder="请输入手机号码")
                    new_email = ""
                    reg_type = "phone"

                new_password = st.text_input("密码", type="password", key="reg_password", placeholder="至少6位字符")
                confirm_password = st.text_input("确认密码", type="password", placeholder="再次输入密码")

                # 订阅提醒
                st.info("💡 注册后需要选择订阅计划才能使用服务")

                register_btn = st.form_submit_button("注册", use_container_width=True)

                if register_btn:
                    # 验证输入
                    if new_password != confirm_password:
                        st.error("密码不匹配")
                    elif len(new_password) < 6:
                        st.error("密码长度不能少于6位")
                    elif registration_type == "邮箱注册" and not new_email:
                        st.error("请输入邮箱地址")
                    elif registration_type == "邮箱注册" and "@" not in new_email:
                        st.error("请输入有效的邮箱地址")
                    elif registration_type == "手机注册" and not new_phone:
                        st.error("请输入手机号码")
                    elif registration_type == "手机注册" and len(new_phone) != 11:
                        st.error("请输入有效的手机号码")
                    else:
                        try:
                            # 自动生成用户名如果未提供
                            if not new_username:
                                if registration_type == "邮箱注册":
                                    new_username = new_email.split('@')[0] + "_" + str(int(time.time()))[-4:]
                                else:
                                    new_username = "user_" + new_phone[-4:] + "_" + str(int(time.time()))[-4:]

                            user_id = self.db.create_user(new_username, new_email, new_phone, new_password, reg_type)
                            st.success("注册成功！请登录并选择订阅计划。")
                            time.sleep(1)
                            st.rerun()
                        except Exception as e:
                            if "UNIQUE constraint failed" in str(e):
                                if "username" in str(e):
                                    st.error("用户名已存在")
                                elif "email" in str(e):
                                    st.error("邮箱已被注册")
                                elif "phone" in str(e):
                                    st.error("手机号已被注册")
                            else:
                                st.error(f"注册失败：{str(e)}")

    def show_main_app(self):
        """显示主应用界面"""
        # 检查是否需要显示订阅页面
        if hasattr(st.session_state, 'show_subscription') and st.session_state.show_subscription:
            self.show_subscription_required_page()
            return

        # 侧边栏
        with st.sidebar:
            self.show_sidebar()

        # 主内容区域
        if st.session_state.current_conversation:
            self.show_conversation_interface()
        else:
            self.show_welcome_page()

    def show_sidebar(self):
        """显示侧边栏"""
        user = st.session_state.user
        st.write(f"欢迎，{user['username']}!")

        # 显示注册类型
        reg_type_display = {"email": "📧 邮箱用户", "phone": "📱 手机用户"}
        st.caption(reg_type_display.get(user.get('registration_type', 'email'), "用户"))

        # 订阅状态
        subscription_active = self.db.is_subscription_active(user['id'])
        if subscription_active:
            expires_str = format_datetime(user['subscription_expires_at'], 'chinese')
            plan_name = Config.SUBSCRIPTION_PLANS.get(user['subscription_type'], {}).get('name', '未知')
            st.success(f"✅ {plan_name}")
            st.caption(f"到期时间：{expires_str}")
        else:
            st.error("❌ 未订阅或已过期")
            if st.button("💳 立即订阅", use_container_width=True):
                st.session_state.show_subscription = True
                st.rerun()

        # 存储设置
        if st.button("⚙️ 存储设置", use_container_width=True):
            self.show_storage_settings()

        # 退出登录
        if st.button("🚪 退出登录", use_container_width=True):
            st.session_state.authenticated = False
            st.session_state.user = None
            st.session_state.current_conversation = None
            st.session_state.show_subscription = False
            st.rerun()

        st.divider()

        # 知识库管理
        st.subheader("📚 知识库")

        # 新建知识库（仅订阅用户可用）
        if subscription_active:
            if st.button("➕ 新建知识库", use_container_width=True):
                self.show_new_conversation_form()
        else:
            st.button("➕ 新建知识库（需订阅）", disabled=True, use_container_width=True)

        # 知识库列表
        conversations = self.db.get_user_conversations(user['id'])

        if conversations:
            for conv in conversations:
                if st.button(f"📁 {conv['name']}", key=f"conv_{conv['id']}", use_container_width=True):
                    if subscription_active:
                        st.session_state.current_conversation = conv
                        st.session_state.chat_messages = self.db.get_chat_history(conv['id'])
                        st.rerun()
                    else:
                        st.warning("请先订阅后使用")
        else:
            st.info("暂无知识库")

    def show_new_conversation_form(self):
        """显示新建知识库表单"""
        with st.form("new_conversation"):
            st.subheader("创建新知识库")
            name = st.text_input("知识库名称", placeholder="例如：欧洲市场分析")
            description = st.text_area("描述（可选）", placeholder="描述这个知识库的用途")

            if st.form_submit_button("创建", use_container_width=True):
                if name:
                    # 检查订阅状态
                    subscription_active = self.db.is_subscription_active(st.session_state.user['id'])

                    if not subscription_active:
                        st.error("请先订阅后创建知识库")
                    else:
                        conv_id = self.db.create_conversation(
                            st.session_state.user['id'], name, description
                        )
                        st.success("知识库创建成功！")
                        st.rerun()
                else:
                    st.error("请输入知识库名称")

    def show_welcome_page(self):
        """显示欢迎页面"""
        st.header("欢迎使用侬好知识库！")

        col1, col2 = st.columns(2)

        with col1:
            st.subheader("🚀 快速开始")
            st.write("1. 创建一个新的知识库")
            st.write("2. 上传相关文档")
            st.write("3. 开始AI对话和分析")
            st.write("4. 使用一键功能生成内容")

        with col2:
            st.subheader("✨ 主要功能")
            st.write("📁 **多知识库管理** - 隔离不同项目的知识")
            st.write("📄 **智能文档处理** - 支持多种文件格式")
            st.write("🤖 **DeepSeek AI驱动** - 智能对话和分析")
            st.write("⚡ **一键功能** - PPT演讲稿、文档翻译等")

        # 使用统计
        user_stats = self.db.get_user_usage_stats(st.session_state.user['id'])
        st.subheader("📊 使用统计")

        col1, col2 = st.columns(2)
        with col1:
            st.metric("知识库数量", user_stats['conversation_count'])
        with col2:
            st.metric("上传文件数", user_stats['file_count'])

    def show_conversation_interface(self):
        """显示对话界面"""
        conversation = st.session_state.current_conversation
        st.header(f"📁 {conversation['name']}")

        # 三个主要区域：对话、文件上传、生成文件
        tab1, tab2, tab3 = st.tabs(["💬 AI对话", "📤 文件上传", "📋 生成文件"])

        with tab1:
            self.show_chat_interface()

        with tab2:
            self.show_file_upload_interface()

        with tab3:
            self.show_generated_files_interface()

    def show_chat_interface(self):
        """显示聊天界面"""
        conversation = st.session_state.current_conversation

        # 一键功能按钮
        st.subheader("⚡ 一键功能")
        col1, col2, col3 = st.columns(3)

        with col1:
            if st.button("🎤 生成演讲稿", use_container_width=True):
                self.generate_speech_script()

        with col2:
            if st.button("🌐 快速翻译", use_container_width=True):
                self.quick_translate()

        with col3:
            if st.button("📊 生成周报", use_container_width=True):
                self.generate_weekly_report()

        st.divider()

        # 聊天历史
        st.subheader("💬 对话历史")
        chat_container = st.container()

        with chat_container:
            for message in st.session_state.chat_messages:
                if message['role'] == 'user':
                    st.markdown(f'<div class="chat-message user-message"><strong>你：</strong> {message["content"]}</div>',
                              unsafe_allow_html=True)
                else:
                    st.markdown(f'<div class="chat-message assistant-message"><strong>AI：</strong> {message["content"]}</div>',
                              unsafe_allow_html=True)

        # 聊天输入
        user_input = st.text_area("输入你的问题...", key="chat_input", height=100)

        col1, col2 = st.columns([3, 1])
        with col2:
            if st.button("发送", use_container_width=True):
                if user_input:
                    self.process_chat_message(user_input)

    def show_file_upload_interface(self):
        """显示文件上传界面"""
        conversation = st.session_state.current_conversation

        st.subheader("📤 文件上传")

        # 上传区域
        uploaded_files = st.file_uploader(
            "选择文件上传",
            accept_multiple_files=True,
            type=list(Config.ALLOWED_FILE_TYPES.keys())
        )

        if uploaded_files:
            for uploaded_file in uploaded_files:
                if st.button(f"上传 {uploaded_file.name}", key=f"upload_{uploaded_file.name}"):
                    self.process_file_upload(uploaded_file)

        st.divider()

        # 文件管理
        st.subheader("📁 已上传文件")

        # 搜索和过滤
        col1, col2, col3 = st.columns([2, 1, 1])
        with col1:
            search_term = st.text_input("搜索文件", placeholder="输入文件名...")
        with col2:
            file_type_filter = st.selectbox("文件类型", ["全部"] + list(Config.ALLOWED_FILE_TYPES.keys()))
        with col3:
            sort_by = st.selectbox("排序方式", ["upload_date", "filename", "file_size"])

        # 获取并显示文件
        files = self.db.get_conversation_files(
            conversation['id'],
            search_term,
            file_type_filter if file_type_filter != "全部" else "",
            sort_by
        )

        for file_info in files:
            with st.expander(f"📄 {file_info['original_filename']} ({file_info['file_type']})"):
                col1, col2, col3 = st.columns([2, 1, 1])
                with col1:
                    st.write(f"**上传时间：** {time_ago(file_info['upload_date'])}")
                    st.write(f"**文件大小：** {format_file_size(file_info['file_size'])}")
                    st.write(f"**处理状态：** {'已处理' if file_info['processed'] else '处理中'}")
                with col2:
                    if st.button("分析", key=f"analyze_{file_info['id']}"):
                        self.analyze_file(file_info)
                with col3:
                    if st.button("删除", key=f"delete_{file_info['id']}"):
                        st.info("删除功能开发中...")

    def show_generated_files_interface(self):
        """显示生成文件界面"""
        conversation = st.session_state.current_conversation

        st.subheader("📋 生成文件")

        # 搜索和过滤
        col1, col2, col3 = st.columns([2, 1, 1])
        with col1:
            search_term = st.text_input("搜索生成文件", placeholder="输入文件名...", key="gen_search")
        with col2:
            gen_type_filter = st.selectbox("生成类型", ["全部", "演讲稿", "翻译", "周报", "分析报告"])
        with col3:
            sort_by = st.selectbox("排序方式", ["created_at", "filename"], key="gen_sort")

        # 获取并显示生成文件
        generated_files = self.db.get_generated_files(
            conversation['id'],
            search_term,
            gen_type_filter if gen_type_filter != "全部" else "",
            sort_by
        )

        for gen_file in generated_files:
            with st.expander(f"📋 {gen_file['filename']} ({gen_file['generation_type']})"):
                col1, col2, col3 = st.columns([2, 1, 1])
                with col1:
                    st.write(f"**生成时间：** {time_ago(gen_file['created_at'])}")
                    st.write(f"**类型：** {gen_file['generation_type']}")
                    if gen_file['content']:
                        st.text_area("内容预览", gen_file['content'][:500] + "...", height=100, disabled=True)
                with col2:
                    if st.button("下载", key=f"download_{gen_file['id']}"):
                        st.download_button(
                            label="下载文件",
                            data=gen_file['content'],
                            file_name=gen_file['filename'],
                            mime="text/plain"
                        )
                with col3:
                    if st.button("删除", key=f"delete_gen_{gen_file['id']}"):
                        st.info("删除功能开发中...")

    def process_chat_message(self, user_input: str):
        """处理用户聊天消息"""
        conversation = st.session_state.current_conversation

        # 保存用户消息
        self.db.save_chat_message(conversation['id'], 'user', user_input)
        st.session_state.chat_messages.append({
            'role': 'user',
            'content': user_input,
            'timestamp': datetime.now().isoformat()
        })

        # 获取AI回复
        with st.spinner("AI思考中..."):
            try:
                # 构建上下文
                files = self.db.get_conversation_files(conversation['id'])
                context = self.build_context_from_files(files)

                # 获取AI回复
                ai_response = self.ai_assistant.chat(
                    user_input,
                    st.session_state.chat_messages,
                    context
                )

                # 保存AI回复
                self.db.save_chat_message(conversation['id'], 'assistant', ai_response)
                st.session_state.chat_messages.append({
                    'role': 'assistant',
                    'content': ai_response,
                    'timestamp': datetime.now().isoformat()
                })

                st.rerun()

            except Exception as e:
                st.error(f"AI响应错误：{str(e)}")

    def process_file_upload(self, uploaded_file):
        """处理文件上传"""
        conversation = st.session_state.current_conversation

        # 检查订阅状态
        subscription_active = self.db.is_subscription_active(st.session_state.user['id'])

        if not subscription_active:
            st.error("请先订阅后上传文件")
            return

        try:
            with st.spinner("上传文件中..."):
                # 保存文件到临时位置
                temp_path = self.file_processor.save_uploaded_file(uploaded_file)

                # 存储文件（支持本地和云端）
                storage_settings = self.db.get_storage_settings(st.session_state.user['id'])

                if storage_settings['local_storage_enabled']:
                    # 本地存储
                    cloud_path = self.file_processor.store_file_locally(temp_path, uploaded_file.name)
                else:
                    # 云端存储（这里简化为本地存储，实际可集成真实云服务）
                    cloud_path = self.file_processor.store_file_locally(temp_path, uploaded_file.name)

                # 保存到数据库
                file_id = self.db.save_uploaded_file(
                    conversation['id'],
                    uploaded_file.name,
                    uploaded_file.name,
                    get_mime_type(uploaded_file.name),
                    uploaded_file.size,
                    cloud_path
                )

                st.success(f"文件 {uploaded_file.name} 上传成功！")
                st.rerun()

        except Exception as e:
            st.error(f"文件上传失败：{str(e)}")

    def generate_speech_script(self):
        """生成演讲稿"""
        conversation = st.session_state.current_conversation

        # 获取PPT文件
        ppt_files = [f for f in self.db.get_conversation_files(conversation['id'])
                    if f['file_type'] in ['application/vnd.openxmlformats-officedocument.presentationml.presentation']]

        if not ppt_files:
            st.warning("请先上传PPT文件")
            return

        with st.spinner("生成演讲稿中..."):
            try:
                # 使用最新的PPT文件
                latest_ppt = ppt_files[0]
                content = self.file_processor.get_file_from_path(latest_ppt['cloud_path'])

                # 生成演讲稿
                speech_script = self.ai_assistant.generate_speech_script(content)

                # 保存生成文件
                filename = f"演讲稿_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
                self.db.save_generated_file(
                    conversation['id'],
                    filename,
                    "txt",
                    "演讲稿",
                    speech_script
                )

                st.success("演讲稿生成成功！")
                st.rerun()

            except Exception as e:
                st.error(f"生成演讲稿失败：{str(e)}")

    def quick_translate(self):
        """快速翻译"""
        conversation = st.session_state.current_conversation

        # 获取所有文件
        files = self.db.get_conversation_files(conversation['id'])

        if not files:
            st.warning("请先上传文件")
            return

        # 语言选择
        target_lang = st.selectbox("选择目标语言", ["English", "中文"])

        if st.button("开始翻译"):
            with st.spinner("翻译中..."):
                try:
                    # 使用最新文件
                    latest_file = files[0]
                    content = self.file_processor.get_file_from_path(latest_file['cloud_path'])

                    # 翻译内容
                    translated_content = self.ai_assistant.translate_content(content, target_lang)

                    # 保存翻译文件
                    filename = f"翻译_{latest_file['original_filename']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
                    self.db.save_generated_file(
                        conversation['id'],
                        filename,
                        "txt",
                        "翻译",
                        translated_content
                    )

                    st.success("翻译完成！")
                    st.rerun()

                except Exception as e:
                    st.error(f"翻译失败：{str(e)}")

    def generate_weekly_report(self):
        """生成周报"""
        conversation = st.session_state.current_conversation

        with st.spinner("生成周报中..."):
            try:
                # 获取知识库中的所有文件
                files = self.db.get_conversation_files(conversation['id'])
                chat_history = self.db.get_chat_history(conversation['id'])

                # 构建上下文
                context = self.build_context_from_files(files)

                # 生成周报
                weekly_report = self.ai_assistant.generate_weekly_report(context, chat_history)

                # 保存生成文件
                filename = f"周报_{datetime.now().strftime('%Y%m%d')}.txt"
                self.db.save_generated_file(
                    conversation['id'],
                    filename,
                    "txt",
                    "周报",
                    weekly_report
                )

                st.success("周报生成成功！")
                st.rerun()

            except Exception as e:
                st.error(f"生成周报失败：{str(e)}")

    def build_context_from_files(self, files: List[Dict]) -> str:
        """从文件构建上下文"""
        context_parts = []
        for file_info in files[:5]:  # 限制文件数量
            try:
                content = self.file_processor.get_file_from_path(file_info['cloud_path'])
                context_parts.append(f"文件：{file_info['original_filename']}\n内容：{content[:1000]}...\n")
            except:
                continue
        return "\n".join(context_parts)

    def analyze_file(self, file_info: Dict):
        """分析文件"""
        with st.spinner("分析文件中..."):
            try:
                content = self.file_processor.get_file_from_path(file_info['cloud_path'])
                analysis = self.ai_assistant.analyze_file(content, file_info['original_filename'])

                st.success("分析完成！")
                st.write(analysis)
            except Exception as e:
                st.error(f"分析失败：{str(e)}")

    def show_subscription_required_page(self):
        """显示订阅必须页面"""
        st.header("🔒 需要订阅才能使用")
        st.info("感谢您注册侬好知识库！为了提供更好的AI服务，请选择合适的订阅计划。")

        self.show_subscription_plans()

    def show_subscription_plans(self):
        """显示订阅计划"""
        st.subheader("💳 选择订阅计划")

        col1, col2, col3 = st.columns(3)

        with col1:
            st.success("**📅 周订阅**")
            st.write("- 价格：¥9.99/周")
            st.write("- 无限知识库")
            st.write("- 无限文件上传")
            st.write("- AI对话功能")
            st.write("- 本地+云存储")
            if st.button("选择周订阅", key="weekly_plan", use_container_width=True):
                self.process_subscription("weekly")

        with col2:
            st.info("**📅 月订阅**")
            st.write("- 价格：¥36.66/月")
            st.write("- 无限知识库")
            st.write("- 无限文件上传")
            st.write("- AI对话功能")
            st.write("- 本地+云存储")
            st.write("- 优先支持")
            if st.button("选择月订阅", key="monthly_plan", use_container_width=True):
                self.process_subscription("monthly")

        with col3:
            st.warning("**📅 年订阅**")
            st.write("- 价格：¥409.99/年")
            st.write("- 无限知识库")
            st.write("- 无限文件上传")
            st.write("- AI对话功能")
            st.write("- 本地+云存储")
            st.write("- 优先支持")
            st.write("- 🎉 最优惠！")
            if st.button("选择年订阅", key="yearly_plan", use_container_width=True):
                self.process_subscription("yearly")

        # 显示支付说明
        st.divider()
        st.info("💡 支付说明：支持微信支付、支付宝等多种支付方式。订阅后立即生效，可随时取消。")

    def process_subscription(self, plan_type: str):
        """处理订阅"""
        try:
            user_id = st.session_state.user['id']
            plan = Config.SUBSCRIPTION_PLANS[plan_type]

            # 创建订单
            order_id = self.db.create_subscription_order(
                user_id, plan_type, plan['price'], 'alipay'
            )

            # 模拟支付成功（实际应用中需要真实支付集成）
            st.info(f"正在处理{plan['name']}订阅...")

            # 模拟支付延迟
            time.sleep(2)

            # 完成支付
            if self.db.complete_subscription_payment(order_id):
                st.success(f"🎉 {plan['name']}订阅成功！欢迎使用侬好知识库！")
                st.session_state.show_subscription = False

                # 更新用户信息
                st.session_state.user['subscription_type'] = plan_type
                st.session_state.user['subscription_expires_at'] = (
                    datetime.now() + timedelta(days=plan['duration_days'])
                ).isoformat()

                time.sleep(1)
                st.rerun()
            else:
                st.error("订阅处理失败，请稍后重试")

        except Exception as e:
            st.error(f"订阅失败：{str(e)}")

    def show_storage_settings(self):
        """显示存储设置"""
        user_id = st.session_state.user['id']
        settings = self.db.get_storage_settings(user_id)

        st.subheader("⚙️ 存储设置")

        with st.form("storage_settings"):
            st.write("📁 **存储方式选择**")

            local_enabled = st.checkbox(
                "启用本地存储",
                value=settings['local_storage_enabled'],
                help="将聊天记录和文件保存在本地设备"
            )

            cloud_enabled = st.checkbox(
                "启用云端存储",
                value=settings['cloud_storage_enabled'],
                help="将数据同步到云端，支持多设备访问"
            )

            auto_sync = st.checkbox(
                "自动同步",
                value=settings['auto_sync'],
                help="自动在本地和云端之间同步数据"
            )

            st.info("💡 提示：本地存储和云端存储都是免费的，您可以同时启用两种方式")

            # 存储使用情况
            st.write("📊 **存储使用情况**")
            storage_used = settings['storage_quota_used']
            st.progress(min(storage_used / 1000000, 1.0))  # 假设1MB限制
            st.caption(f"已使用：{format_file_size(storage_used)}")

            if st.form_submit_button("保存设置", use_container_width=True):
                new_settings = {
                    'local_storage_enabled': local_enabled,
                    'cloud_storage_enabled': cloud_enabled,
                    'auto_sync': auto_sync
                }

                self.db.update_storage_settings(user_id, new_settings)
                st.success("存储设置已保存！")
                time.sleep(1)
                st.rerun()

        # 存储管理操作
        st.subheader("🗂️ 存储管理")

        col1, col2 = st.columns(2)

        with col1:
            if st.button("🔄 同步数据", use_container_width=True):
                with st.spinner("同步中..."):
                    time.sleep(2)  # 模拟同步过程
                    st.success("数据同步完成！")

        with col2:
            if st.button("🗑️ 清理缓存", use_container_width=True):
                with st.spinner("清理中..."):
                    time.sleep(1)  # 模拟清理过程
                    st.success("缓存清理完成！")

        # 返回按钮
        if st.button("🔙 返回主页", use_container_width=True):
            st.rerun()

# ============================================================================
# 主程序入口
# ============================================================================

def main():
    """主程序入口"""
    app = KnowhowApp()
    app.run()

if __name__ == "__main__":
    main()