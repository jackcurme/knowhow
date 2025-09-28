# knowhow (侬好) - AI知识库应用

基于DeepSeek API的智能职场知识库应用，支持文档上传、AI对话、一键功能和云存储。

## 功能特性

- 🧠 **AI智能对话** - 基于DeepSeek API的智能对话和分析
- 📁 **多知识库管理** - 创建和管理多个独立的知识库
- 📄 **文档处理** - 支持PDF、Word、Excel、PPT、图片等多种格式
- ⚡ **一键功能** - PPT生成演讲稿、文档翻译、周报生成
- ☁️ **云端存储** - 支持AWS S3和阿里云OSS
- 💳 **订阅付费** - 支持支付宝和微信支付
- 🔍 **智能搜索** - 文件和生成内容的搜索和过滤

## 快速开始

### 1. 环境要求

- Python 3.8+
- pip 包管理器

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 配置环境变量

创建 `.env` 文件并配置以下环境变量：

```env
# DeepSeek API
DEEPSEEK_API_KEY=your-deepseek-api-key

# 云存储配置 (可选，不配置将使用本地存储)
# AWS S3
AWS_ACCESS_KEY_ID=your-aws-access-key
AWS_SECRET_ACCESS_KEY=your-aws-secret-key
AWS_BUCKET_NAME=your-s3-bucket
AWS_REGION=us-east-1

# 阿里云OSS
OSS_ACCESS_KEY_ID=your-oss-access-key
OSS_ACCESS_KEY_SECRET=your-oss-secret-key
OSS_BUCKET_NAME=your-oss-bucket
OSS_ENDPOINT=oss-cn-hangzhou.aliyuncs.com

# 支付配置 (可选)
ALIPAY_APP_ID=your-alipay-app-id
ALIPAY_PRIVATE_KEY=your-alipay-private-key
ALIPAY_PUBLIC_KEY=your-alipay-public-key

WECHAT_MCHID=your-wechat-mchid
WECHAT_PRIVATE_KEY=your-wechat-private-key
WECHAT_CERT_SERIAL_NO=your-wechat-cert-serial
```

### 4. 运行应用

```bash
streamlit run main.py
```

应用将在 http://localhost:8501 启动。

## 项目结构

```
knowhow/
├── main.py              # 主应用入口
├── config.py            # 配置管理
├── database.py          # 数据库管理
├── auth.py             # 用户认证
├── file_processor.py   # 文件处理
├── ai_assistant.py     # AI助手
├── cloud_storage.py    # 云存储
├── payment.py          # 支付处理
├── utils.py            # 工具函数
├── requirements.txt    # 依赖列表
└── README.md           # 项目说明
```

## 使用指南

### 1. 用户注册和登录

- 首次使用需要注册账户
- 注册后自动获得7天免费试用
- 免费试用可创建1个知识库，上传5个文件

### 2. 创建知识库

- 点击"新建知识库"创建专属知识空间
- 为知识库命名，如"欧洲市场分析"
- 每个知识库独立管理文件和对话

### 3. 上传文档

- 支持拖拽或选择文件上传
- 支持格式：PDF、Word、Excel、PPT、图片、CSV、TXT
- 文件自动处理并提取关键信息

### 4. AI对话

- 在对话界面输入问题
- AI基于上传的文档内容回答
- 支持多轮对话和上下文理解

### 5. 一键功能

#### PPT生成演讲稿
- 上传PPT文件
- 点击"生成演讲稿"
- AI自动生成完整演讲稿文档

#### 文档翻译
- 上传任意文档
- 选择目标语言
- 一键生成翻译版本

#### 周报生成
- 基于知识库内容
- AI自动生成工作周报
- 包含进展、数据、计划等

### 6. 文件管理

- 按日期、类型、名称搜索文件
- 查看文件处理状态
- 删除不需要的文件

### 7. 生成文件管理

- 查看所有AI生成的内容
- 按类型和时间筛选
- 下载或删除生成文件

## API配置

### DeepSeek API

1. 注册DeepSeek账户：https://platform.deepseek.com
2. 获取API密钥
3. 设置环境变量`DEEPSEEK_API_KEY`

### 云存储配置

#### AWS S3
1. 创建AWS账户和S3存储桶
2. 获取访问密钥
3. 配置相关环境变量

#### 阿里云OSS
1. 开通阿里云OSS服务
2. 创建存储桶
3. 获取AccessKey
4. 配置相关环境变量

### 支付配置

#### 支付宝
1. 注册支付宝开放平台账户
2. 创建应用获取APPID
3. 配置RSA密钥
4. 设置相关环境变量

#### 微信支付
1. 注册微信商户平台账户
2. 获取商户号和API密钥
3. 下载证书文件
4. 配置相关环境变量

## 开发说明

### 主要依赖

- **Streamlit** - Web界面框架
- **OpenAI** - DeepSeek API调用
- **PyPDF2** - PDF文档处理
- **python-docx** - Word文档处理
- **pandas** - 数据表格处理
- **python-pptx** - PowerPoint处理
- **Pillow** - 图像处理
- **boto3** - AWS S3集成
- **oss2** - 阿里云OSS集成
- **SQLite3** - 数据库存储

### 扩展功能

如需添加新功能，可以：

1. 在`ai_assistant.py`中添加新的AI功能
2. 在`file_processor.py`中添加新的文件格式支持
3. 在`main.py`中添加新的界面组件
4. 在`config.py`中添加新的配置选项

### 数据库架构

应用使用SQLite数据库，包含以下表：

- `users` - 用户信息
- `conversations` - 知识库/对话
- `uploaded_files` - 上传文件
- `generated_files` - 生成文件
- `chat_messages` - 聊天记录
- `file_embeddings` - 向量嵌入

## 故障排除

### 常见问题

1. **DeepSeek API调用失败**
   - 检查API密钥是否正确
   - 确认网络连接正常
   - 验证API余额是否充足

2. **文件上传失败**
   - 检查文件格式是否支持
   - 确认文件大小不超过50MB
   - 检查云存储配置

3. **支付功能异常**
   - 验证支付配置是否正确
   - 检查商户状态是否正常
   - 确认回调地址配置

### 日志查看

应用运行时会在控制台输出日志信息，包括：
- 错误信息
- API调用状态
- 文件处理进度
- 支付状态变化

## 部署说明

### 本地部署

按照快速开始指南即可在本地运行。

### 生产部署

1. **环境准备**
   ```bash
   pip install -r requirements.txt
   export DEEPSEEK_API_KEY=your-api-key
   # 设置其他环境变量
   ```

2. **运行应用**
   ```bash
   streamlit run main.py --server.port 8501 --server.address 0.0.0.0
   ```

3. **反向代理**
   使用nginx等配置HTTPS和域名

4. **数据备份**
   定期备份SQLite数据库文件

## 许可证

本项目采用MIT许可证。

## 支持

如有问题或建议，请联系开发团队。

---

**knowhow (侬好)** - 让AI助力你的职场效率提升！