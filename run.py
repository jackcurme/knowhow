#!/usr/bin/env python3
"""
启动脚本 - knowhow (侬好) AI知识库应用
"""

import os
import sys
import subprocess
from pathlib import Path

def check_python_version():
    """检查Python版本"""
    if sys.version_info < (3, 8):
        print("❌ 错误：需要Python 3.8或更高版本")
        print(f"当前版本：{sys.version}")
        sys.exit(1)
    else:
        print(f"✅ Python版本检查通过：{sys.version}")

def check_dependencies():
    """检查依赖包是否安装"""
    required_packages = [
        'streamlit',
        'openai',
        'pandas',
        'PyPDF2',
        'python-docx',
        'Pillow'
    ]

    missing_packages = []

    for package in required_packages:
        try:
            __import__(package.replace('-', '_'))
            print(f"✅ {package} 已安装")
        except ImportError:
            missing_packages.append(package)
            print(f"❌ {package} 未安装")

    if missing_packages:
        print(f"\n缺少以下依赖包：{', '.join(missing_packages)}")
        print("请运行：pip install -r requirements.txt")
        return False

    return True

def check_config():
    """检查配置"""
    config_warnings = []

    # 检查DeepSeek API密钥
    if not os.getenv('DEEPSEEK_API_KEY'):
        config_warnings.append("DEEPSEEK_API_KEY 未设置")

    # 检查云存储配置
    aws_configured = all([
        os.getenv('AWS_ACCESS_KEY_ID'),
        os.getenv('AWS_SECRET_ACCESS_KEY'),
        os.getenv('AWS_BUCKET_NAME')
    ])

    oss_configured = all([
        os.getenv('OSS_ACCESS_KEY_ID'),
        os.getenv('OSS_ACCESS_KEY_SECRET'),
        os.getenv('OSS_BUCKET_NAME')
    ])

    if not aws_configured and not oss_configured:
        config_warnings.append("云存储未配置，将使用本地存储")

    if config_warnings:
        print("\n⚠️ 配置警告：")
        for warning in config_warnings:
            print(f"  - {warning}")
        print("\n建议：创建.env文件并配置相关环境变量")
        print("详细配置说明请参考README.md")
    else:
        print("✅ 配置检查通过")

def create_directories():
    """创建必要的目录"""
    directories = [
        'local_storage',
        'temp'
    ]

    for directory in directories:
        Path(directory).mkdir(exist_ok=True)
        print(f"✅ 目录创建：{directory}")

def run_application():
    """运行应用"""
    print("\n🚀 启动knowhow应用...")
    print("应用将在 http://localhost:8501 运行")
    print("按 Ctrl+C 停止应用\n")

    try:
        # 运行Streamlit应用
        subprocess.run([
            sys.executable, '-m', 'streamlit', 'run', 'main.py',
            '--server.port', '8501',
            '--server.address', '0.0.0.0',
            '--browser.gatherUsageStats', 'false'
        ])
    except KeyboardInterrupt:
        print("\n\n👋 应用已停止")
    except Exception as e:
        print(f"\n❌ 启动失败：{str(e)}")
        sys.exit(1)

def main():
    """主函数"""
    print("=" * 60)
    print("🧠 knowhow (侬好) - AI知识库应用")
    print("=" * 60)

    # 检查Python版本
    check_python_version()

    # 检查依赖
    if not check_dependencies():
        sys.exit(1)

    # 检查配置
    check_config()

    # 创建目录
    create_directories()

    # 运行应用
    run_application()

if __name__ == "__main__":
    main()