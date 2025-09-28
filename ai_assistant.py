import openai
import json
import time
from typing import List, Dict, Optional, Any
from datetime import datetime
import numpy as np
from config import Config

try:
    import faiss
except ImportError:
    faiss = None

class DeepSeekAssistant:
    def __init__(self):
        # Initialize OpenAI client with DeepSeek API
        self.client = openai.OpenAI(
            api_key=Config.DEEPSEEK_API_KEY,
            base_url=Config.DEEPSEEK_BASE_URL
        )

        self.model_name = "deepseek-chat"
        self.embedding_model = "text-embedding-ada-002"  # Fallback to OpenAI embeddings

        # Initialize FAISS index for vector storage
        self.vector_dimension = 1536  # OpenAI embedding dimension
        self.faiss_index = None
        self.init_vector_store()

    def init_vector_store(self):
        """Initialize FAISS vector store"""
        if faiss:
            self.faiss_index = faiss.IndexFlatL2(self.vector_dimension)
        else:
            print("FAISS未安装，向量搜索功能将被禁用")

    def chat(self, user_message: str, chat_history: List[Dict], context: str = "") -> str:
        """Generate chat response using DeepSeek API"""
        try:
            # Build conversation context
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
        """Build messages array for API call"""
        messages = []

        # System message with context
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

        # Add recent chat history (last 10 messages)
        recent_history = chat_history[-10:] if len(chat_history) > 10 else chat_history
        for msg in recent_history:
            if msg['role'] in ['user', 'assistant']:
                messages.append({
                    "role": msg['role'],
                    "content": msg['content']
                })

        # Add current user message
        messages.append({"role": "user", "content": user_message})

        return messages

    def analyze_file(self, content: str, filename: str) -> str:
        """Analyze uploaded file content"""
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
        """Generate speech script from PPT content"""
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
        """Translate content to target language"""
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
        """Generate weekly report based on knowledge base"""
        # Extract recent activities from chat history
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

    def summarize_content(self, content: str, summary_type: str = "general") -> str:
        """Summarize content with different types"""
        if summary_type == "executive":
            focus = "重点关注关键决策点、核心指标和高层需要了解的信息"
        elif summary_type == "technical":
            focus = "重点关注技术细节、实现方案和专业内容"
        elif summary_type == "brief":
            focus = "简洁概述，突出要点"
        else:
            focus = "全面概述主要内容和关键信息"

        prompt = f"""请对以下内容进行总结：

内容：
{content[:3000]}

总结要求：
- {focus}
- 保持逻辑清晰
- 突出重要信息
- 用简洁的中文表达

请提供总结："""

        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=1500,
                temperature=0.3
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"内容总结失败：{str(e)}"

    def extract_keywords(self, content: str) -> List[str]:
        """Extract keywords from content"""
        prompt = f"""从以下内容中提取关键词：

内容：
{content[:2000]}

请提取10-15个最重要的关键词，用逗号分隔，只返回关键词列表，不需要其他说明。"""

        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
                temperature=0.1
            )

            keywords_text = response.choices[0].message.content
            keywords = [kw.strip() for kw in keywords_text.split(',')]
            return keywords[:15]  # Limit to 15 keywords

        except Exception as e:
            print(f"关键词提取失败：{str(e)}")
            return []

    def process_file_for_embeddings(self, file_id: str, content: str):
        """Process file content for vector embeddings"""
        if not faiss or not self.faiss_index:
            return

        try:
            # Chunk the content
            from file_processor import FileProcessor
            processor = FileProcessor()
            chunks = processor.chunk_text_for_embeddings(content)

            # Generate embeddings for each chunk
            for i, chunk in enumerate(chunks):
                try:
                    # This would use a proper embedding model
                    # For now, create dummy embeddings
                    embedding = np.random.rand(self.vector_dimension).astype('float32')

                    # Add to FAISS index
                    self.faiss_index.add(np.array([embedding]))

                    # Store chunk text mapping (in production, use database)
                    # This is a simplified implementation

                except Exception as e:
                    print(f"处理文本块失败 {i}: {str(e)}")

        except Exception as e:
            print(f"文件向量化处理失败：{str(e)}")

    def search_similar_content(self, query: str, top_k: int = 5) -> List[Dict]:
        """Search for similar content using vector similarity"""
        if not faiss or not self.faiss_index:
            return []

        try:
            # Generate query embedding (dummy implementation)
            query_embedding = np.random.rand(self.vector_dimension).astype('float32')

            # Search in FAISS index
            distances, indices = self.faiss_index.search(np.array([query_embedding]), top_k)

            # Return results (simplified)
            results = []
            for i, (distance, index) in enumerate(zip(distances[0], indices[0])):
                if index != -1:  # Valid index
                    results.append({
                        "index": int(index),
                        "similarity": float(1 / (1 + distance)),  # Convert distance to similarity
                        "content": f"相似内容片段 {index}"  # Placeholder
                    })

            return results

        except Exception as e:
            print(f"相似内容搜索失败：{str(e)}")
            return []

    def generate_custom_content(self, content_type: str, context: str, requirements: str = "") -> str:
        """Generate custom content based on type and requirements"""
        content_templates = {
            "report": "专业报告，包含数据分析和结论建议",
            "proposal": "项目提案，包含目标、方案和预期结果",
            "manual": "操作手册，包含详细步骤和注意事项",
            "presentation": "演示文稿内容，结构清晰、重点突出",
            "email": "商务邮件，语言得体、内容准确"
        }

        template_desc = content_templates.get(content_type, "通用文档")

        prompt = f"""基于以下内容和要求，生成{template_desc}：

参考内容：
{context[:2000]}

具体要求：
{requirements if requirements else '无特殊要求'}

请生成符合{content_type}类型特点的内容，要求：
1. 结构完整、逻辑清晰
2. 内容准确、语言专业
3. 格式规范、便于阅读
4. 符合商务文档标准

请用中文生成内容。"""

        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=3000,
                temperature=0.6
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"{content_type}生成失败：{str(e)}"

    def get_content_insights(self, content: str) -> Dict[str, Any]:
        """Get insights and analytics from content"""
        prompt = f"""分析以下内容并提供洞察：

内容：
{content[:2000]}

请提供JSON格式的分析结果，包含：
1. content_type: 内容类型
2. word_count: 大概字数
3. main_topics: 主要话题列表
4. sentiment: 情感倾向（正面/负面/中性）
5. complexity: 复杂程度（简单/中等/复杂）
6. key_insights: 关键洞察列表
7. actionable_items: 可执行项目列表

只返回JSON，不要其他内容。"""

        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=1000,
                temperature=0.3
            )

            # Try to parse JSON response
            try:
                insights = json.loads(response.choices[0].message.content)
                return insights
            except json.JSONDecodeError:
                return {
                    "content_type": "unknown",
                    "error": "解析分析结果失败"
                }

        except Exception as e:
            return {
                "content_type": "unknown",
                "error": f"内容洞察分析失败：{str(e)}"
            }

    def health_check(self) -> Dict[str, Any]:
        """Check AI service health"""
        try:
            start_time = time.time()

            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": "Hello"}],
                max_tokens=10
            )

            response_time = time.time() - start_time

            return {
                "status": "healthy",
                "response_time": response_time,
                "model": self.model_name,
                "timestamp": datetime.now().isoformat()
            }

        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }