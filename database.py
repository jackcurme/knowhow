import sqlite3
import uuid
import hashlib
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any
import json

class DatabaseManager:
    def __init__(self, db_path: str = "knowhow.db"):
        self.db_path = db_path
        self.init_database()

    def init_database(self):
        """Initialize database tables"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # Users table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    subscription_type TEXT DEFAULT 'trial',
                    subscription_expires_at TIMESTAMP,
                    is_active BOOLEAN DEFAULT 1
                )
            ''')

            # Conversations (Knowledge bases) table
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

            # Uploaded files table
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

            # Generated files table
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

            # Chat messages table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (conversation_id) REFERENCES conversations (id)
                )
            ''')

            # File embeddings table (for FAISS vector storage)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS file_embeddings (
                    id TEXT PRIMARY KEY,
                    file_id TEXT NOT NULL,
                    chunk_text TEXT NOT NULL,
                    embedding_vector TEXT,
                    chunk_index INTEGER,
                    FOREIGN KEY (file_id) REFERENCES uploaded_files (id)
                )
            ''')

            conn.commit()

    def create_user(self, username: str, email: str, password: str) -> str:
        """Create a new user"""
        user_id = str(uuid.uuid4())
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        trial_expires = datetime.now() + timedelta(days=7)

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO users (id, username, email, password_hash, subscription_expires_at)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, username, email, password_hash, trial_expires))
            conn.commit()

        return user_id

    def authenticate_user(self, username: str, password: str) -> Optional[Dict]:
        """Authenticate user and return user data"""
        password_hash = hashlib.sha256(password.encode()).hexdigest()

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, username, email, subscription_type, subscription_expires_at, is_active
                FROM users WHERE username = ? AND password_hash = ?
            ''', (username, password_hash))

            result = cursor.fetchone()
            if result:
                return {
                    "id": result[0],
                    "username": result[1],
                    "email": result[2],
                    "subscription_type": result[3],
                    "subscription_expires_at": result[4],
                    "is_active": bool(result[5])
                }
        return None

    def create_conversation(self, user_id: str, name: str, description: str = "") -> str:
        """Create a new conversation/knowledge base"""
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
        """Get all conversations for a user"""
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
        """Save uploaded file metadata"""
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
        """Get files for a conversation with search and filter options"""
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
        """Save generated file metadata"""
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
        """Get generated files for a conversation"""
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
        """Save chat message"""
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
        """Get chat history for a conversation"""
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

    def update_subscription(self, user_id: str, subscription_type: str, expires_at: datetime):
        """Update user subscription"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE users
                SET subscription_type = ?, subscription_expires_at = ?
                WHERE id = ?
            ''', (subscription_type, expires_at, user_id))
            conn.commit()

    def is_subscription_active(self, user_id: str) -> bool:
        """Check if user subscription is active"""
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
        """Get user usage statistics"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # Get conversation count
            cursor.execute('SELECT COUNT(*) FROM conversations WHERE user_id = ?', (user_id,))
            conversation_count = cursor.fetchone()[0]

            # Get total uploaded files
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

    def authenticate_user_by_id(self, user_id: str) -> Optional[Dict]:
        """Get user data by ID"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, username, email, subscription_type, subscription_expires_at, is_active
                FROM users WHERE id = ?
            ''', (user_id,))

            result = cursor.fetchone()
            if result:
                return {
                    "id": result[0],
                    "username": result[1],
                    "email": result[2],
                    "subscription_type": result[3],
                    "subscription_expires_at": result[4],
                    "is_active": bool(result[5])
                }
        return None