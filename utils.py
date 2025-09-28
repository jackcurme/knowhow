import os
import uuid
import hashlib
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
import tempfile

def generate_unique_id() -> str:
    """Generate a unique ID"""
    return str(uuid.uuid4())

def generate_short_id() -> str:
    """Generate a short unique ID"""
    return str(uuid.uuid4())[:8]

def hash_string(text: str) -> str:
    """Generate SHA256 hash of a string"""
    return hashlib.sha256(text.encode()).hexdigest()

def format_file_size(size_bytes: int) -> str:
    """Format file size in human readable format"""
    if size_bytes == 0:
        return "0 B"

    size_names = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes = size_bytes / 1024.0
        i += 1

    return f"{size_bytes:.1f} {size_names[i]}"

def format_datetime(dt: Union[datetime, str], format_type: str = "default") -> str:
    """Format datetime for display"""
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
    """Get relative time string (e.g., '2 hours ago')"""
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

def validate_email(email: str) -> bool:
    """Validate email format"""
    import re
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def sanitize_filename(filename: str) -> str:
    """Sanitize filename for safe storage"""
    import re
    # Remove or replace unsafe characters
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # Remove leading/trailing spaces and dots
    filename = filename.strip(' .')
    # Limit length
    if len(filename) > 255:
        name, ext = os.path.splitext(filename)
        filename = name[:255-len(ext)] + ext
    return filename

def chunk_list(lst: List, chunk_size: int) -> List[List]:
    """Split list into chunks"""
    return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]

def deep_merge_dicts(dict1: Dict, dict2: Dict) -> Dict:
    """Deep merge two dictionaries"""
    result = dict1.copy()
    for key, value in dict2.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge_dicts(result[key], value)
        else:
            result[key] = value
    return result

def safe_json_loads(json_str: str, default: Any = None) -> Any:
    """Safely load JSON string"""
    try:
        return json.loads(json_str)
    except (json.JSONDecodeError, TypeError):
        return default

def safe_json_dumps(obj: Any, default: str = "{}") -> str:
    """Safely dump object to JSON string"""
    try:
        return json.dumps(obj, ensure_ascii=False, indent=2)
    except (TypeError, ValueError):
        return default

def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """Truncate text to specified length"""
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix

def extract_text_preview(text: str, max_words: int = 50) -> str:
    """Extract preview text with word boundary"""
    words = text.split()
    if len(words) <= max_words:
        return text
    return " ".join(words[:max_words]) + "..."

def is_valid_url(url: str) -> bool:
    """Check if string is a valid URL"""
    import re
    pattern = re.compile(
        r'^https?://'  # http:// or https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain...
        r'localhost|'  # localhost...
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE)
    return pattern.match(url) is not None

def get_file_extension(filename: str) -> str:
    """Get file extension without dot"""
    return os.path.splitext(filename)[1].lower().lstrip('.')

def get_mime_type(filename: str) -> str:
    """Get MIME type based on file extension"""
    from config import Config
    ext = get_file_extension(filename)
    return Config.ALLOWED_FILE_TYPES.get(ext, 'application/octet-stream')

def create_temp_file(content: str, suffix: str = ".txt") -> str:
    """Create temporary file with content"""
    temp_file = tempfile.NamedTemporaryFile(mode='w', suffix=suffix, delete=False, encoding='utf-8')
    temp_file.write(content)
    temp_file.close()
    return temp_file.name

def cleanup_temp_files(file_paths: List[str]):
    """Clean up multiple temporary files"""
    for file_path in file_paths:
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            print(f"清理临时文件失败 {file_path}: {str(e)}")

def get_system_info() -> Dict[str, Any]:
    """Get basic system information"""
    import platform
    import psutil

    try:
        return {
            "platform": platform.system(),
            "platform_version": platform.version(),
            "python_version": platform.python_version(),
            "cpu_count": psutil.cpu_count(),
            "memory_total": psutil.virtual_memory().total,
            "memory_available": psutil.virtual_memory().available,
            "disk_usage": psutil.disk_usage('/').percent if platform.system() != 'Windows' else psutil.disk_usage('C:').percent,
            "timestamp": datetime.now().isoformat()
        }
    except ImportError:
        return {
            "platform": platform.system(),
            "python_version": platform.python_version(),
            "timestamp": datetime.now().isoformat()
        }

def retry_operation(func, max_retries: int = 3, delay: float = 1.0, backoff: float = 2.0):
    """Retry operation with exponential backoff"""
    for attempt in range(max_retries):
        try:
            return func()
        except Exception as e:
            if attempt == max_retries - 1:
                raise e
            time.sleep(delay * (backoff ** attempt))

def rate_limit_check(user_id: str, action: str, limit: int, window: int = 3600) -> bool:
    """Simple rate limiting check (in-memory, not persistent)"""
    # This is a simplified implementation
    # In production, you'd use Redis or database
    current_time = int(time.time())
    window_start = current_time - window

    # For now, just return True (no rate limiting)
    return True

class Logger:
    """Simple logger utility"""

    def __init__(self, name: str = "knowhow", level: str = "INFO"):
        self.name = name
        self.level = level

    def _log(self, level: str, message: str, **kwargs):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        extra_info = " ".join([f"{k}={v}" for k, v in kwargs.items()])
        log_line = f"[{timestamp}] {level} [{self.name}] {message}"
        if extra_info:
            log_line += f" | {extra_info}"
        print(log_line)

    def info(self, message: str, **kwargs):
        self._log("INFO", message, **kwargs)

    def warning(self, message: str, **kwargs):
        self._log("WARNING", message, **kwargs)

    def error(self, message: str, **kwargs):
        self._log("ERROR", message, **kwargs)

    def debug(self, message: str, **kwargs):
        if self.level == "DEBUG":
            self._log("DEBUG", message, **kwargs)

def create_logger(name: str = "knowhow") -> Logger:
    """Create a logger instance"""
    return Logger(name)

def measure_time(func):
    """Decorator to measure function execution time"""
    def wrapper(*args, **kwargs):
        start_time = time.time()
        result = func(*args, **kwargs)
        end_time = time.time()
        execution_time = end_time - start_time
        print(f"{func.__name__} 执行时间: {execution_time:.2f}秒")
        return result
    return wrapper

def cache_result(ttl: int = 300):
    """Simple cache decorator with TTL"""
    cache = {}

    def decorator(func):
        def wrapper(*args, **kwargs):
            # Create cache key
            key = f"{func.__name__}_{hash(str(args) + str(kwargs))}"
            current_time = time.time()

            # Check cache
            if key in cache:
                cached_result, cached_time = cache[key]
                if current_time - cached_time < ttl:
                    return cached_result

            # Execute function and cache result
            result = func(*args, **kwargs)
            cache[key] = (result, current_time)

            # Clean old cache entries
            if len(cache) > 100:  # Prevent memory leak
                expired_keys = [k for k, (_, t) in cache.items() if current_time - t > ttl]
                for k in expired_keys:
                    del cache[k]

            return result
        return wrapper
    return decorator

def get_client_ip(request_headers: Dict) -> str:
    """Get client IP from request headers"""
    # Check various headers for real IP
    headers_to_check = [
        'X-Forwarded-For',
        'X-Real-IP',
        'CF-Connecting-IP',
        'X-Cluster-Client-IP'
    ]

    for header in headers_to_check:
        if header in request_headers:
            ip = request_headers[header].split(',')[0].strip()
            if ip and ip != 'unknown':
                return ip

    return 'unknown'

def format_currency(amount: float, currency: str = "CNY") -> str:
    """Format currency amount"""
    if currency == "CNY":
        return f"¥{amount:.2f}"
    elif currency == "USD":
        return f"${amount:.2f}"
    else:
        return f"{amount:.2f} {currency}"

def generate_verification_code(length: int = 6) -> str:
    """Generate numeric verification code"""
    import random
    return ''.join([str(random.randint(0, 9)) for _ in range(length)])

def mask_sensitive_data(data: str, mask_char: str = "*", keep_start: int = 2, keep_end: int = 2) -> str:
    """Mask sensitive data like phone numbers, emails"""
    if len(data) <= keep_start + keep_end:
        return mask_char * len(data)

    start = data[:keep_start]
    end = data[-keep_end:] if keep_end > 0 else ""
    middle_length = len(data) - keep_start - keep_end
    middle = mask_char * middle_length

    return start + middle + end