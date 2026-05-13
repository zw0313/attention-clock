#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
番茄钟应用 - AI分析界面
分析专注数据，提供AI驱动的专注建议
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
from utils.ai_analysis import AIFocusAnalyzer


class AIAnalysisWindow(tk.Toplevel):
    """AI分析界面窗口"""

    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.title("AI 专注分析")
        self.geometry("700x650")
        self.configure(bg="#f8f9fa")
        self.resizable(False, False)

        self.analyzer = AIFocusAnalyzer()
        self.report_text = None

        # 创建界面
        self._create_widgets()
        # 执行分析
        self._run_analysis()

    def _create_widgets(self):
        """创建界面组件"""
        # 顶部栏
        top_frame = tk.Frame(self, bg="#f8f9fa", height=60)
        top_frame.pack(fill="x", padx=20, pady=(10, 5))
        top_frame.pack_propagate(False)

        # 返回按钮
        back_btn = tk.Button(
            top_frame,
            text="返回",
            command=self._go_back,
            font=("Microsoft YaHei UI", 12),
            bg="#f8f9fa",
            fg="#7f8c8d",
            relief="flat",
            padx=10
        )
        back_btn.pack(side="left")
        back_btn.bind("<Enter>", lambda e: back_btn.configure(bg="#e0e0e0"))
        back_btn.bind("<Leave>", lambda e: back_btn.configure(bg="#f8f9fa"))

        # 标题
        title_label = tk.Label(
            top_frame,
            text="AI 专注分析",
            font=("Microsoft YaHei UI", 18, "bold"),
            bg="#f8f9fa",
            fg="#2c3e50"
        )
        title_label.pack(side="left", padx=20)

        # 分析按钮
        self.refresh_btn = tk.Button(
            top_frame,
            text="重新分析",
            command=self._run_analysis,
            font=("Microsoft YaHei UI", 11),
            bg="#9b59b6",
            fg="white",
            relief="flat",
            padx=15,
            pady=5
        )
        self.refresh_btn.pack(side="right")
        self.refresh_btn.bind("<Enter>", lambda e: self.refresh_btn.configure(bg="#8e44ad"))
        self.refresh_btn.bind("<Leave>", lambda e: self.refresh_btn.configure(bg="#9b59b6"))

        # API配置提示
        self.api_hint_label = tk.Label(
            top_frame,
            text="未配置API密钥，仅生成基础报告",
            font=("Microsoft YaHei UI", 9),
            bg="#f8f9fa",
            fg="#e74c3c"
        )
        self.api_hint_label.pack(side="right", padx=10)

        # 分析中提示
        self.loading_frame = tk.Frame(self, bg="#ffffff")
        self.loading_frame.pack(fill="both", expand=True, padx=40, pady=20)

        self.loading_label = tk.Label(
            self.loading_frame,
            text="正在分析您的专注数据...",
            font=("Microsoft YaHei UI", 14),
            bg="#ffffff",
            fg="#7f8c8d"
        )
        self.loading_label.pack(expand=True)

        # 结果区域（初始隐藏）
        self.result_frame = tk.Frame(self, bg="#ffffff", relief="flat", bd=2)
        # 结果文本区域
        self.result_text = scrolledtext.ScrolledText(
            self.result_frame,
            font=("Microsoft YaHei UI", 11),
            bg="#ffffff",
            fg="#2c3e50",
            relief="flat",
            wrap="word",
            height=20
        )
        self.result_text.pack(fill="both", expand=True, padx=10, pady=10)
        self.result_text.config(state="disabled")

    def _run_analysis(self):
        """运行AI分析"""
        # 显示加载界面
        self.loading_frame.pack(fill="both", expand=True, padx=40, pady=20)
        if hasattr(self, 'result_frame'):
            self.result_frame.pack_forget()

        # 禁用按钮
        self.refresh_btn.config(state="disabled", text="分析中...")

        # 检查是否有数据
        records = self.analyzer.load_activity_records()
        stats = self.analyzer.load_stats()

        if not records and not stats:
            self.loading_label.config(text="暂无数据，请先进行一些专注会话")
            self.refresh_btn.config(state="normal", text="重新分析")
            return

        # 在后台线程执行分析
        thread = threading.Thread(target=self._do_analysis, daemon=True)
        thread.start()

    def _do_analysis(self):
        """在后台线程执行分析"""
        try:
            report = self.analyzer.analyze(days=7)
            self.after(0, lambda: self._show_result(report))
        except Exception as e:
            self.after(0, lambda: self._show_error(str(e)))

    def _show_result(self, report):
        """显示分析结果"""
        # 隐藏加载界面，显示结果
        self.loading_frame.pack_forget()
        self.result_frame.pack(fill="both", expand=True, padx=40, pady=20)

        # 启用文本编辑并插入内容
        self.result_text.config(state="normal")
        self.result_text.delete("1.0", "end")
        self.result_text.insert("1.0", report)
        self.result_text.config(state="disabled")

        # 更新按钮状态
        self.refresh_btn.config(state="normal", text="重新分析")

        # 检查API配置状态，更新提示
        if self.analyzer.client:
            self.api_hint_label.config(text="已连接AI分析", fg="#27ae60")
        else:
            self.api_hint_label.config(text="未配置API密钥，仅基础报告", fg="#e74c3c")

    def _show_error(self, error_msg):
        """显示错误"""
        self.loading_label.config(text=f"分析失败: {error_msg}")
        self.refresh_btn.config(state="normal", text="重新分析")

    def _go_back(self):
        """返回主菜单"""
        if hasattr(self, 'parent'):
            self.parent.deiconify()
        self.destroy()

    def destroy(self):
        """销毁窗口时清理资源"""
        super().destroy()