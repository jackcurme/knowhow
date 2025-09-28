import os
import tempfile
import uuid
from typing import Dict, List, Optional, Any
import pandas as pd
from PIL import Image
import io
import base64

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

from config import Config

class FileProcessor:
    def __init__(self):
        self.temp_dir = tempfile.gettempdir()

    def save_uploaded_file(self, uploaded_file) -> str:
        """Save uploaded file to temporary location"""
        # Generate unique filename
        file_id = str(uuid.uuid4())
        file_extension = os.path.splitext(uploaded_file.name)[1]
        temp_filename = f"{file_id}{file_extension}"
        temp_path = os.path.join(self.temp_dir, temp_filename)

        # Save file
        with open(temp_path, "wb") as f:
            f.write(uploaded_file.getvalue())

        return temp_path

    def extract_content(self, file_path: str, mime_type: str) -> str:
        """Extract text content from various file types"""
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
        """Extract content from text file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except UnicodeDecodeError:
            # Try with different encoding
            with open(file_path, 'r', encoding='gbk') as f:
                return f.read()

    def _extract_pdf(self, file_path: str) -> str:
        """Extract content from PDF file"""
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
        """Extract content from DOCX file"""
        if not Document:
            return "Word文档处理库未安装，请安装python-docx"

        try:
            doc = Document(file_path)
            text_content = []

            # Extract paragraphs
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_content.append(paragraph.text)

            # Extract tables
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
        """Extract content from Excel/CSV file"""
        try:
            # Determine file type
            if file_path.endswith('.csv'):
                df = pd.read_csv(file_path, encoding='utf-8')
            else:
                df = pd.read_excel(file_path)

            # Convert to string representation
            content_parts = []
            content_parts.append(f"数据表格 ({df.shape[0]}行, {df.shape[1]}列)")
            content_parts.append("列名：" + ", ".join(df.columns.tolist()))

            # Sample data (first 10 rows)
            if len(df) > 0:
                content_parts.append("\n数据样本：")
                content_parts.append(df.head(10).to_string())

            # Basic statistics for numeric columns
            numeric_cols = df.select_dtypes(include=['number']).columns
            if len(numeric_cols) > 0:
                content_parts.append("\n数值列统计：")
                content_parts.append(df[numeric_cols].describe().to_string())

            return "\n".join(content_parts)
        except Exception as e:
            return f"表格文件处理错误：{str(e)}"

    def _extract_pptx(self, file_path: str) -> str:
        """Extract content from PowerPoint file"""
        if not Presentation:
            return "PowerPoint处理库未安装，请安装python-pptx"

        try:
            prs = Presentation(file_path)
            text_content = []

            for slide_num, slide in enumerate(prs.slides, 1):
                slide_text = [f"幻灯片 {slide_num}："]

                # Extract text from shapes
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        slide_text.append(shape.text.strip())

                text_content.append("\n".join(slide_text))

            return "\n\n".join(text_content)
        except Exception as e:
            return f"PowerPoint处理错误：{str(e)}"

    def _extract_image_metadata(self, file_path: str) -> str:
        """Extract metadata from image file"""
        try:
            with Image.open(file_path) as img:
                metadata = []
                metadata.append(f"图片格式：{img.format}")
                metadata.append(f"尺寸：{img.size[0]} x {img.size[1]}")
                metadata.append(f"模式：{img.mode}")

                # Get EXIF data if available
                if hasattr(img, '_getexif') and img._getexif():
                    exif = img._getexif()
                    if exif:
                        metadata.append("EXIF信息：")
                        for key, value in exif.items():
                            if key in [271, 272, 306]:  # Make, Model, DateTime
                                metadata.append(f"  {key}: {value}")

                return "\n".join(metadata)
        except Exception as e:
            return f"图片处理错误：{str(e)}"

    def extract_content_from_cloud(self, cloud_path: str) -> str:
        """Extract content from file stored in cloud"""
        # This would integrate with cloud storage to download and process
        # For now, return placeholder
        return f"从云端文件提取内容：{cloud_path}"

    def get_file_info(self, file_path: str) -> Dict[str, Any]:
        """Get comprehensive file information"""
        try:
            stat = os.stat(file_path)
            file_info = {
                "size": stat.st_size,
                "created": stat.st_ctime,
                "modified": stat.st_mtime,
                "extension": os.path.splitext(file_path)[1].lower(),
                "basename": os.path.basename(file_path)
            }

            # Determine MIME type
            extension = file_info["extension"]
            if extension in Config.ALLOWED_FILE_TYPES:
                file_info["mime_type"] = Config.ALLOWED_FILE_TYPES[extension.lstrip('.')]
            else:
                file_info["mime_type"] = "application/octet-stream"

            return file_info
        except Exception as e:
            return {"error": str(e)}

    def validate_file(self, uploaded_file) -> Dict[str, Any]:
        """Validate uploaded file against constraints"""
        validation_result = {
            "valid": True,
            "errors": [],
            "warnings": []
        }

        # Check file size
        if uploaded_file.size > Config.MAX_FILE_SIZE_MB * 1024 * 1024:
            validation_result["valid"] = False
            validation_result["errors"].append(
                f"文件大小超过限制（{Config.MAX_FILE_SIZE_MB}MB）"
            )

        # Check file type
        file_extension = os.path.splitext(uploaded_file.name)[1].lower().lstrip('.')
        if file_extension not in Config.ALLOWED_FILE_TYPES:
            validation_result["valid"] = False
            validation_result["errors"].append(
                f"不支持的文件类型：{file_extension}"
            )

        # Check filename
        if not uploaded_file.name or len(uploaded_file.name.strip()) == 0:
            validation_result["valid"] = False
            validation_result["errors"].append("文件名不能为空")

        return validation_result

    def create_file_preview(self, file_path: str, max_length: int = 500) -> str:
        """Create a preview of file content"""
        try:
            content = self.extract_content(file_path, self.get_file_info(file_path)["mime_type"])
            if len(content) > max_length:
                return content[:max_length] + "..."
            return content
        except Exception as e:
            return f"预览生成失败：{str(e)}"

    def chunk_text_for_embeddings(self, text: str, chunk_size: int = 1000, overlap: int = 200) -> List[str]:
        """Split text into chunks for embedding processing"""
        if len(text) <= chunk_size:
            return [text]

        chunks = []
        start = 0

        while start < len(text):
            end = start + chunk_size
            if end >= len(text):
                chunks.append(text[start:])
                break

            # Try to break at sentence or paragraph boundary
            chunk = text[start:end]
            last_sentence = max(
                chunk.rfind('。'),
                chunk.rfind('！'),
                chunk.rfind('？'),
                chunk.rfind('.'),
                chunk.rfind('!'),
                chunk.rfind('?'),
                chunk.rfind('\n')
            )

            if last_sentence > start + chunk_size // 2:
                chunk = text[start:start + last_sentence + 1]
                start = start + last_sentence + 1
            else:
                start = end - overlap

            chunks.append(chunk.strip())

        return [chunk for chunk in chunks if chunk.strip()]

    def cleanup_temp_file(self, file_path: str):
        """Clean up temporary file"""
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            print(f"清理临时文件失败：{str(e)}")

    def get_supported_formats(self) -> Dict[str, List[str]]:
        """Get list of supported file formats by category"""
        return {
            "文档": ["txt", "pdf", "doc", "docx"],
            "表格": ["xlsx", "xls", "csv"],
            "演示": ["ppt", "pptx"],
            "图片": ["png", "jpg", "jpeg"]
        }