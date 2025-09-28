import streamlit as st
import time
from datetime import datetime
from typing import Dict, List, Optional

# Import our modules
from config import Config
from database import DatabaseManager
from auth import AuthManager
from file_processor import FileProcessor
from ai_assistant import DeepSeekAssistant
from cloud_storage import CloudStorageManager
from payment import PaymentManager

# Page configuration
st.set_page_config(
    page_title=f"{Config.APP_NAME_CN} - AI知识库",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for clean UI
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
    .quick-action-btn {
        width: 100%;
        margin: 0.5rem 0;
        padding: 1rem;
        background: linear-gradient(45deg, #007bff, #0056b3);
        color: white;
        border: none;
        border-radius: 8px;
        font-size: 1.1rem;
        font-weight: bold;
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

class KnowhowApp:
    def __init__(self):
        self.db = DatabaseManager()
        self.auth = AuthManager(self.db)
        self.file_processor = FileProcessor()
        self.ai_assistant = DeepSeekAssistant()
        self.cloud_storage = CloudStorageManager()
        self.payment_manager = PaymentManager()

        # Initialize session state
        if 'authenticated' not in st.session_state:
            st.session_state.authenticated = False
        if 'user' not in st.session_state:
            st.session_state.user = None
        if 'current_conversation' not in st.session_state:
            st.session_state.current_conversation = None
        if 'chat_messages' not in st.session_state:
            st.session_state.chat_messages = []

    def run(self):
        """Main application entry point"""
        # Header
        st.markdown('<div class="main-header">', unsafe_allow_html=True)
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.title(f"🧠 {Config.APP_NAME_CN}")
            st.caption("AI驱动的职场知识库")
        st.markdown('</div>', unsafe_allow_html=True)

        # Authentication check
        if not st.session_state.authenticated:
            self.show_auth_page()
        else:
            self.show_main_app()

    def show_auth_page(self):
        """Authentication page"""
        tab1, tab2 = st.tabs(["登录", "注册"])

        with tab1:
            st.subheader("登录")
            with st.form("login_form"):
                username = st.text_input("用户名")
                password = st.text_input("密码", type="password")
                login_btn = st.form_submit_button("登录", use_container_width=True)

                if login_btn:
                    user = self.auth.authenticate(username, password)
                    if user:
                        st.session_state.authenticated = True
                        st.session_state.user = user
                        st.success("登录成功！")
                        st.rerun()
                    else:
                        st.error("用户名或密码错误")

        with tab2:
            st.subheader("注册")
            with st.form("register_form"):
                new_username = st.text_input("用户名", key="reg_username")
                new_email = st.text_input("邮箱", key="reg_email")
                new_password = st.text_input("密码", type="password", key="reg_password")
                confirm_password = st.text_input("确认密码", type="password")
                register_btn = st.form_submit_button("注册", use_container_width=True)

                if register_btn:
                    if new_password != confirm_password:
                        st.error("密码不匹配")
                    elif len(new_password) < 6:
                        st.error("密码长度不能少于6位")
                    else:
                        try:
                            user_id = self.auth.register(new_username, new_email, new_password)
                            st.success("注册成功！请登录")
                        except Exception as e:
                            st.error(f"注册失败：{str(e)}")

    def show_main_app(self):
        """Main application interface"""
        # Sidebar
        with st.sidebar:
            self.show_sidebar()

        # Main content area
        if st.session_state.current_conversation:
            self.show_conversation_interface()
        else:
            self.show_welcome_page()

    def show_sidebar(self):
        """Sidebar with conversations and user info"""
        # User info
        user = st.session_state.user
        st.write(f"欢迎，{user['username']}!")

        # Subscription status
        subscription_active = self.db.is_subscription_active(user['id'])
        if subscription_active:
            st.success(f"订阅状态：{user['subscription_type']}")
        else:
            st.warning("订阅已过期")
            if st.button("续费订阅", use_container_width=True):
                self.show_payment_options()

        # Logout button
        if st.button("退出登录", use_container_width=True):
            st.session_state.authenticated = False
            st.session_state.user = None
            st.session_state.current_conversation = None
            st.rerun()

        st.divider()

        # Conversations management
        st.subheader("知识库")

        # New conversation button
        if st.button("➕ 新建知识库", use_container_width=True):
            self.show_new_conversation_form()

        # List conversations
        conversations = self.db.get_user_conversations(user['id'])

        for conv in conversations:
            if st.button(f"📁 {conv['name']}", key=f"conv_{conv['id']}", use_container_width=True):
                st.session_state.current_conversation = conv
                st.session_state.chat_messages = self.db.get_chat_history(conv['id'])
                st.rerun()

    def show_new_conversation_form(self):
        """Form to create new conversation"""
        with st.form("new_conversation"):
            st.subheader("创建新知识库")
            name = st.text_input("知识库名称", placeholder="例如：欧洲市场分析")
            description = st.text_area("描述（可选）", placeholder="描述这个知识库的用途")

            if st.form_submit_button("创建", use_container_width=True):
                if name:
                    # Check limits for free users
                    user_stats = self.db.get_user_usage_stats(st.session_state.user['id'])
                    subscription_active = self.db.is_subscription_active(st.session_state.user['id'])

                    if not subscription_active and user_stats['conversation_count'] >= Config.FREE_TRIAL_CONVERSATIONS:
                        st.error("免费试用只能创建1个知识库，请升级订阅")
                    else:
                        conv_id = self.db.create_conversation(
                            st.session_state.user['id'], name, description
                        )
                        st.success("知识库创建成功！")
                        st.rerun()
                else:
                    st.error("请输入知识库名称")

    def show_welcome_page(self):
        """Welcome page when no conversation is selected"""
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

        # Show user statistics
        user_stats = self.db.get_user_usage_stats(st.session_state.user['id'])
        st.subheader("📊 使用统计")

        col1, col2 = st.columns(2)
        with col1:
            st.metric("知识库数量", user_stats['conversation_count'])
        with col2:
            st.metric("上传文件数", user_stats['file_count'])

    def show_conversation_interface(self):
        """Main conversation interface"""
        conversation = st.session_state.current_conversation
        st.header(f"📁 {conversation['name']}")

        # Three main areas: Chat, File Upload, Generated Files
        tab1, tab2, tab3 = st.tabs(["💬 AI对话", "📤 文件上传", "📋 生成文件"])

        with tab1:
            self.show_chat_interface()

        with tab2:
            self.show_file_upload_interface()

        with tab3:
            self.show_generated_files_interface()

    def show_chat_interface(self):
        """Chat interface with AI"""
        conversation = st.session_state.current_conversation

        # Quick action buttons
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

        # Chat history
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

        # Chat input
        user_input = st.text_area("输入你的问题...", key="chat_input", height=100)

        col1, col2 = st.columns([3, 1])
        with col2:
            if st.button("发送", use_container_width=True):
                if user_input:
                    self.process_chat_message(user_input)

    def show_file_upload_interface(self):
        """File upload and management interface"""
        conversation = st.session_state.current_conversation

        st.subheader("📤 文件上传")

        # Upload area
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

        # File management
        st.subheader("📁 已上传文件")

        # Search and filter
        col1, col2, col3 = st.columns([2, 1, 1])
        with col1:
            search_term = st.text_input("搜索文件", placeholder="输入文件名...")
        with col2:
            file_type_filter = st.selectbox("文件类型", ["全部"] + list(Config.ALLOWED_FILE_TYPES.keys()))
        with col3:
            sort_by = st.selectbox("排序方式", ["upload_date", "filename", "file_size"])

        # Get and display files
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
                    st.write(f"**上传时间：** {file_info['upload_date']}")
                    st.write(f"**文件大小：** {file_info['file_size']} bytes")
                    st.write(f"**处理状态：** {'已处理' if file_info['processed'] else '处理中'}")
                with col2:
                    if st.button("分析", key=f"analyze_{file_info['id']}"):
                        self.analyze_file(file_info)
                with col3:
                    if st.button("删除", key=f"delete_{file_info['id']}"):
                        self.delete_file(file_info)

    def show_generated_files_interface(self):
        """Generated files management interface"""
        conversation = st.session_state.current_conversation

        st.subheader("📋 生成文件")

        # Search and filter
        col1, col2, col3 = st.columns([2, 1, 1])
        with col1:
            search_term = st.text_input("搜索生成文件", placeholder="输入文件名...", key="gen_search")
        with col2:
            gen_type_filter = st.selectbox("生成类型", ["全部", "演讲稿", "翻译", "周报", "分析报告"])
        with col3:
            sort_by = st.selectbox("排序方式", ["created_at", "filename"], key="gen_sort")

        # Get and display generated files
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
                    st.write(f"**生成时间：** {gen_file['created_at']}")
                    st.write(f"**类型：** {gen_file['generation_type']}")
                    if gen_file['content']:
                        st.text_area("内容预览", gen_file['content'][:500] + "...", height=100, disabled=True)
                with col2:
                    if st.button("下载", key=f"download_{gen_file['id']}"):
                        self.download_generated_file(gen_file)
                with col3:
                    if st.button("删除", key=f"delete_gen_{gen_file['id']}"):
                        self.delete_generated_file(gen_file)

    def process_chat_message(self, user_input: str):
        """Process user chat message"""
        conversation = st.session_state.current_conversation

        # Save user message
        self.db.save_chat_message(conversation['id'], 'user', user_input)
        st.session_state.chat_messages.append({
            'role': 'user',
            'content': user_input,
            'timestamp': datetime.now().isoformat()
        })

        # Get AI response
        with st.spinner("AI思考中..."):
            try:
                # Get conversation context
                files = self.db.get_conversation_files(conversation['id'])
                context = self.build_context_from_files(files)

                # Get AI response
                ai_response = self.ai_assistant.chat(
                    user_input,
                    st.session_state.chat_messages,
                    context
                )

                # Save AI response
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
        """Process uploaded file"""
        conversation = st.session_state.current_conversation

        # Check subscription limits
        user_stats = self.db.get_user_usage_stats(st.session_state.user['id'])
        subscription_active = self.db.is_subscription_active(st.session_state.user['id'])

        if not subscription_active and user_stats['file_count'] >= Config.FREE_TRIAL_FILE_UPLOADS:
            st.error("免费试用只能上传5个文件，请升级订阅")
            return

        try:
            with st.spinner("上传文件中..."):
                # Save file locally first
                temp_path = self.file_processor.save_uploaded_file(uploaded_file)

                # Process file content
                content = self.file_processor.extract_content(temp_path, uploaded_file.type)

                # Upload to cloud storage
                cloud_path = self.cloud_storage.upload_file(temp_path, uploaded_file.name)

                # Save to database
                file_id = self.db.save_uploaded_file(
                    conversation['id'],
                    uploaded_file.name,
                    uploaded_file.name,
                    uploaded_file.type,
                    uploaded_file.size,
                    cloud_path
                )

                # Process with AI for embeddings
                self.ai_assistant.process_file_for_embeddings(file_id, content)

                st.success(f"文件 {uploaded_file.name} 上传成功！")
                st.rerun()

        except Exception as e:
            st.error(f"文件上传失败：{str(e)}")

    def generate_speech_script(self):
        """Generate speech script from PPT"""
        conversation = st.session_state.current_conversation

        # Get PPT files
        ppt_files = self.db.get_conversation_files(conversation['id'], file_type="pptx")

        if not ppt_files:
            st.warning("请先上传PPT文件")
            return

        with st.spinner("生成演讲稿中..."):
            try:
                # Use the latest PPT file
                latest_ppt = ppt_files[0]
                content = self.file_processor.extract_content_from_cloud(latest_ppt['cloud_path'])

                # Generate speech script
                speech_script = self.ai_assistant.generate_speech_script(content)

                # Save generated file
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
        """Quick translation of documents"""
        conversation = st.session_state.current_conversation

        # Get all files
        files = self.db.get_conversation_files(conversation['id'])

        if not files:
            st.warning("请先上传文件")
            return

        # Language selection
        target_lang = st.selectbox("选择目标语言", ["English", "中文"])

        if st.button("开始翻译"):
            with st.spinner("翻译中..."):
                try:
                    # Use the latest file
                    latest_file = files[0]
                    content = self.file_processor.extract_content_from_cloud(latest_file['cloud_path'])

                    # Translate content
                    translated_content = self.ai_assistant.translate_content(content, target_lang)

                    # Save translated file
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
        """Generate weekly report"""
        conversation = st.session_state.current_conversation

        with st.spinner("生成周报中..."):
            try:
                # Get all files in the conversation
                files = self.db.get_conversation_files(conversation['id'])
                chat_history = self.db.get_chat_history(conversation['id'])

                # Build context
                context = self.build_context_from_files(files)

                # Generate weekly report
                weekly_report = self.ai_assistant.generate_weekly_report(context, chat_history)

                # Save generated file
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
        """Build context string from uploaded files"""
        context_parts = []
        for file_info in files:
            try:
                content = self.file_processor.extract_content_from_cloud(file_info['cloud_path'])
                context_parts.append(f"文件：{file_info['original_filename']}\n内容：{content[:1000]}...\n")
            except:
                continue
        return "\n".join(context_parts)

    def show_payment_options(self):
        """Show payment options"""
        st.subheader("💳 选择订阅计划")

        col1, col2 = st.columns(2)

        with col1:
            st.info("**周订阅**\n- 价格：¥9.9/周\n- 无限知识库\n- 无限文件上传\n- AI功能")
            if st.button("选择周订阅", use_container_width=True):
                self.process_payment("weekly")

        with col2:
            st.success("**月订阅**\n- 价格：¥26.6/月\n- 无限知识库\n- 无限文件上传\n- AI功能\n- 优先支持")
            if st.button("选择月订阅", use_container_width=True):
                self.process_payment("monthly")

    def process_payment(self, plan_type: str):
        """Process payment"""
        try:
            payment_url = self.payment_manager.create_payment(
                st.session_state.user['id'],
                plan_type,
                Config.SUBSCRIPTION_PLANS[plan_type]['price']
            )
            st.info(f"请完成支付：{payment_url}")
        except Exception as e:
            st.error(f"支付处理失败：{str(e)}")

    def analyze_file(self, file_info: Dict):
        """Analyze specific file"""
        with st.spinner("分析文件中..."):
            try:
                content = self.file_processor.extract_content_from_cloud(file_info['cloud_path'])
                analysis = self.ai_assistant.analyze_file(content, file_info['original_filename'])

                st.success("分析完成！")
                st.write(analysis)
            except Exception as e:
                st.error(f"分析失败：{str(e)}")

    def delete_file(self, file_info: Dict):
        """Delete file"""
        # Implementation for file deletion
        st.info("文件删除功能待实现")

    def download_generated_file(self, gen_file: Dict):
        """Download generated file"""
        # Implementation for file download
        st.download_button(
            label="下载文件",
            data=gen_file['content'],
            file_name=gen_file['filename'],
            mime="text/plain"
        )

    def delete_generated_file(self, gen_file: Dict):
        """Delete generated file"""
        # Implementation for generated file deletion
        st.info("文件删除功能待实现")

# Main entry point
def main():
    app = KnowhowApp()
    app.run()

if __name__ == "__main__":
    main()