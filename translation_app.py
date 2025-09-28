import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import google.generativeai as genai
import os
import threading

# --- 安全检查和 Gemini API 配置 ---
# 从环境变量中获取 API 密钥
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    # 如果在GUI启动前就失败，这是一个备用方案
    print("错误：未找到 GEMINI_API_KEY 环境变量。")
    print("请访问 https://aistudio.google.com/app/apikey 获取密钥并设置环境变量。")
    # 在GUI中显示错误会更好
    # messagebox.showerror("API Key Error", "GEMINI_API_KEY environment variable not found.")
    # exit() # 如果没有GUI，则退出

try:
    genai.configure(api_key=API_KEY)
except Exception as e:
    print(f"配置 Gemini API 时出错: {e}")
    # messagebox.showerror("API Configuration Error", f"Failed to configure Gemini API: {e}")
    # exit()

class TranslationApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Gemini 文件翻译器")
        self.root.geometry("550x400")

        self.filepath = ""
        self.is_translating = False

        # --- 样式配置 ---
        style = ttk.Style()
        style.configure("TButton", padding=6, relief="flat", font=('Helvetica', 10))
        style.configure("TLabel", padding=5, font=('Helvetica', 10))
        style.configure("TEntry", padding=5)
        style.configure("TFrame", padding=10)

        main_frame = ttk.Frame(root, padding="10 10 10 10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # --- 文件选择 ---
        file_frame = ttk.Frame(main_frame)
        file_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(file_frame, text="要翻译的文件:").pack(side=tk.LEFT, padx=(0, 10))
        
        self.file_label = ttk.Label(file_frame, text="尚未选择文件", relief="sunken", width=40)
        self.file_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.browse_button = ttk.Button(file_frame, text="浏览...", command=self.select_file)
        self.browse_button.pack(side=tk.RIGHT, padx=(10, 0))

        # --- 语言选择 ---
        lang_frame = ttk.Frame(main_frame)
        lang_frame.pack(fill=tk.X, pady=10)

        languages = ["自动检测", "中文", "英语", "西班牙语", "法语", "德语", "日语", "韩语"]
        
        self.source_lang = tk.StringVar(value="自动检测")
        self.target_lang = tk.StringVar(value="中文")

        ttk.Label(lang_frame, text="源语言:").grid(row=0, column=0, sticky=tk.W)
        source_menu = ttk.OptionMenu(lang_frame, self.source_lang, *languages)
        source_menu.grid(row=0, column=1, padx=10, sticky=tk.EW)

        ttk.Label(lang_frame, text="目标语言:").grid(row=0, column=2, sticky=tk.W, padx=(20, 0))
        target_menu = ttk.OptionMenu(lang_frame, self.target_lang, *languages[1:]) # 目标语言不能是自动检测
        target_menu.grid(row=0, column=3, padx=10, sticky=tk.EW)
        
        lang_frame.column_configure(1, weight=1)
        lang_frame.column_configure(3, weight=1)

        # --- 翻译按钮 ---
        self.translate_button = ttk.Button(main_frame, text="开始翻译", command=self.start_translation_thread)
        self.translate_button.pack(pady=15, ipady=5)

        # --- 状态/进度条 ---
        self.status_label = ttk.Label(main_frame, text="准备就绪", anchor=tk.CENTER)
        self.status_label.pack(fill=tk.X, pady=5)
        
        self.progress_bar = ttk.Progressbar(main_frame, mode='indeterminate')
        self.progress_bar.pack(fill=tk.X, pady=5)

        # --- 检查 API 密钥 ---
        if not API_KEY:
            self.show_api_key_error()

    def show_api_key_error(self):
        messagebox.showerror(
            "API 密钥错误",
            "未找到 GEMINI_API_KEY 环境变量。\n\n"
            "请访问 https://aistudio.google.com/app/apikey 获取您的密钥，"
            "并将其设置为您系统的环境变量后，重启本程序。"
        )
        self.translate_button.config(state=tk.DISABLED)
        self.browse_button.config(state=tk.DISABLED)
        self.status_label.config(text="错误：API 密钥未配置")

    def select_file(self):
        path = filedialog.askopenfilename(
            title="选择一个文本文件",
            filetypes=(("文本文件", "*.txt"), ("所有文件", "*.*"))
        )
        if path:
            self.filepath = path
            # 只显示文件名，而不是完整路径
            self.file_label.config(text=os.path.basename(path))

    def start_translation_thread(self):
        if self.is_translating:
            return
            
        if not self.filepath:
            messagebox.showwarning("没有文件", "请先选择一个要翻译的文件。")
            return

        # 使用线程以避免GUI冻结
        self.is_translating = True
        self.translate_button.config(state=tk.DISABLED)
        self.status_label.config(text="正在翻译中，请稍候...")
        self.progress_bar.start()
        
        thread = threading.Thread(target=self.translate_file)
        thread.daemon = True
        thread.start()

    def translate_file(self):
        try:
            with open(self.filepath, 'r', encoding='utf-8') as f:
                content = f.read()

            model = genai.GenerativeModel('gemini-pro')
            
            source_language = self.source_lang.get()
            target_language = self.target_lang.get()

            prompt = (
                f"请将以下文本从 {source_language} 翻译成 {target_language}。"
                "请不要添加任何额外的评论、解释或格式。只提供纯粹的翻译文本。\n\n"
                f"要翻译的文本:\n---\n{content}"
            )

            response = model.generate_content(prompt)
            translated_text = response.text

            # 创建新文件名
            path_parts = os.path.splitext(self.filepath)
            new_filepath = f"{path_parts[0]}_translated_to_{target_language}{path_parts[1]}"

            with open(new_filepath, 'w', encoding='utf-8') as f:
                f.write(translated_text)

            # 在主线程中更新GUI
            self.root.after(0, self.translation_finished, new_filepath)

        except Exception as e:
            # 在主线程中更新GUI
            self.root.after(0, self.translation_error, e)

    def translation_finished(self, new_filepath):
        self.is_translating = False
        self.translate_button.config(state=tk.NORMAL)
        self.progress_bar.stop()
        self.status_label.config(text="翻译完成！")
        messagebox.showinfo("成功", f"文件已成功翻译并保存为:\n{new_filepath}")

    def translation_error(self, error):
        self.is_translating = False
        self.translate_button.config(state=tk.NORMAL)
        self.progress_bar.stop()
        self.status_label.config(text="翻译失败。")
        messagebox.showerror("翻译错误", f"发生错误: {error}")


if __name__ == "__main__":
    root = tk.Tk()
    app = TranslationApp(root)
    root.mainloop()
