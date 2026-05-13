#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI 数据分析模块
分析番茄钟收集的后台数据，提供专注建议
支持Kim和OpenAI兼容的API
"""

import json
import os
import sys
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from dataclasses import dataclass, field


# 尝试导入OpenAI SDK (用于Kimi等兼容API)
try:
    import openai
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    print("警告: OpenAI SDK 未安装，请运行: pip install openai")


@dataclass
class FocusMetrics:
    """专注力指标数据类"""
    total_focus_minutes: int = 0  # 总专注时间（分钟）
    total_sessions: int = 0  # 总会话数
    average_distraction_ratio: float = 0.0  # 平均分心比例
    average_session_length: float = 0.0  # 平均会话时长
    total_window_switches: int = 0  # 总窗口切换次数
    productivity_score: float = 0.0  # 生产效率评分 (0-100)

    # 时段分析
    morning_focus_pct: float = 0.0  # 上午专注占比
    afternoon_focus_pct: float = 0.0  # 下午专注占比
    evening_focus_pct: float = 0.0  # 晚间专注占比

    # 分类统计
    category_distribution: Dict[str, int] = field(default_factory=dict)  # 分类分布
    distracting_apps: List[tuple] = field(default_factory=list)  # 分心应用列表


@dataclass
class DailyData:
    """单日数据"""
    date: str
    focus_minutes: int
    session_count: int
    distraction_ratio: float
    top_activities: List[dict] = field(default_factory=list)


class AIFocusAnalyzer:
    """AI专注力分析器"""

    def __init__(self, api_key: str = None, provider: str = "kimi"):
        """
        初始化分析器
        :param api_key: API密钥，如果为None则尝试从环境变量读取
        :param provider: AI提供商，支持 "kimi", "openai", "anthropic"
        """
        self.client = None
        self.provider = provider
        self._init_client(api_key)

        # 数据路径
        self._setup_paths()

    def _init_client(self, api_key: str = None):
        """初始化AI客户端"""
        # 优先使用传入的API密钥
        if not api_key:
            if self.provider == "kimi":
                api_key = os.environ.get("KIMI_API_KEY")
            elif self.provider == "openai":
                api_key = os.environ.get("OPENAI_API_KEY")
            else:
                api_key = os.environ.get("ANTHROPIC_API_KEY")

        # 如果环境变量没有，尝试从配置文件读取
        if not api_key:
            try:
                import utils.config as config_module
                config = config_module.ConfigManager()
                if self.provider == "kimi":
                    api_key = config.get("kimi_api_key")
                elif self.provider == "openai":
                    api_key = config.get("openai_api_key")
            except:
                pass

        if not api_key:
            print("警告: 未配置API密钥，AI分析功能不可用")
            print("请设置 KIMI_API_KEY 环境变量")
            return

        # 根据提供商初始化客户端
        if self.provider == "kimi":
            # Kimi (Moonshot) 使用 OpenAI 兼容API
            self.client = openai.OpenAI(
                api_key=api_key,
                base_url="https://api.moonshot.cn/v1"
            )
            self.model_name = "moonshot-v1-8k"
            print("AI分析器已初始化，使用Kimi模型进行分析")
        elif self.provider == "openai":
            self.client = openai.OpenAI(api_key=api_key)
            self.model_name = "gpt-3.5-turbo"
            print("AI分析器已初始化，使用OpenAI模型进行分析")

        self._setup_paths()

    def _setup_paths(self):
        """设置数据路径"""
        # 获取项目根目录
        utils_dir = os.path.dirname(os.path.abspath(__file__))
        self.project_root = os.path.dirname(utils_dir)

        self.activity_file = os.path.join(self.project_root, "activity_records.json")
        self.stats_file = os.path.join(self.project_root, "stats.json")

    def load_activity_records(self) -> Dict[str, List[dict]]:
        """加载活动记录"""
        if not os.path.exists(self.activity_file):
            return {}

        try:
            with open(self.activity_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"加载活动记录失败: {e}")
            return {}

    def load_stats(self) -> Dict[str, int]:
        """加载统计数据"""
        if not os.path.exists(self.stats_file):
            return {}

        try:
            with open(self.stats_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"加载统计数据失败: {e}")
            return {}

    def calculate_metrics(self, days: int = 7) -> FocusMetrics:
        """
        计算指定天数的专注力指标
        :param days: 分析天数，默认7天
        :return: FocusMetrics对象
        """
        records = self.load_activity_records()
        stats = self.load_stats()

        metrics = FocusMetrics()
        metrics_dict = {}

        # 计算总专注时间和会话数
        today = datetime.now().date()

        for i in range(days):
            date = today - timedelta(days=i)
            date_str = date.strftime("%Y-%m-%d")

            # 从stats获取专注时间
            focus_minutes = stats.get(date_str, 0)
            metrics.total_focus_minutes += focus_minutes

            # 从activity_records获取会话数据
            day_records = records.get(date_str, [])
            metrics.total_sessions += len(day_records)

            for session in day_records:
                metrics.total_window_switches += session.get("total_switches", 0)

                # 计算分心比例
                dr = session.get("distraction_ratio", 0)
                if dr > 0:
                    if metrics_dict.get("distraction_sums") is None:
                        metrics_dict["distraction_sums"] = 0
                        metrics_dict["distraction_counts"] = 0
                    metrics_dict["distraction_sums"] += dr
                    metrics_dict["distraction_counts"] += 1

                # 时段分析
                start_time = session.get("start_time", "")
                if start_time:
                    try:
                        hour = int(start_time.split("T")[1].split(":")[0])
                        if 6 <= hour < 12:
                            metrics.morning_focus_pct += session.get("focus_duration", 0)
                        elif 12 <= hour < 18:
                            metrics.afternoon_focus_pct += session.get("focus_duration", 0)
                        else:
                            metrics.evening_focus_pct += session.get("focus_duration", 0)
                    except:
                        pass

        # 计算平均值
        if metrics.total_sessions > 0:
            metrics.average_session_length = metrics.total_focus_minutes / metrics.total_sessions
            if metrics_dict.get("distraction_counts", 0) > 0:
                metrics.average_distraction_ratio = metrics_dict["distraction_sums"] / metrics_dict["distraction_counts"]

        # 计算生产效率评分 (基于分心比例)
        if metrics.average_distraction_ratio > 0:
            metrics.productivity_score = max(0, min(100, (1 - metrics.average_distraction_ratio) * 100))
        else:
            metrics.productivity_score = 100

        # 归一化时段占比
        total_time = metrics.morning_focus_pct + metrics.afternoon_focus_pct + metrics.evening_focus_pct
        if total_time > 0:
            metrics.morning_focus_pct = round(metrics.morning_focus_pct / total_time * 100, 1)
            metrics.afternoon_focus_pct = round(metrics.afternoon_focus_pct / total_time * 100, 1)
            metrics.evening_focus_pct = round(metrics.evening_focus_pct / total_time * 100, 1)

        # 统计分类分布
        category_counts = {}
        app_durations = {}

        for day_records in records.values():
            for session in day_records:
                for activity in session.get("activities", []):
                    # 分类统计
                    category = activity.get("window_category", "未分类")
                    category_counts[category] = category_counts.get(category, 0) + activity.get("duration", 0)

                    # 分心应用记录
                    if activity.get("is_distracting", False):
                        app_name = activity.get("window_title", activity.get("domain", "未知"))
                        app_durations[app_name] = app_durations.get(app_name, 0) + activity.get("duration", 0)

        metrics.category_distribution = category_counts

        # 排序分心应用
        sorted_distracting = sorted(app_durations.items(), key=lambda x: x[1], reverse=True)
        metrics.distracting_apps = sorted_distracting[:5]

        return metrics

    def get_daily_data(self, days: int = 7) -> List[DailyData]:
        """获取每日数据摘要"""
        records = self.load_activity_records()
        stats = self.load_stats()

        daily_data = []
        today = datetime.now().date()

        for i in range(days):
            date = today - timedelta(days=i)
            date_str = date.strftime("%Y-%m-%d")

            day_records = records.get(date_str, [])
            focus_minutes = stats.get(date_str, 0)

            # 计算分心比例
            total_dr = 0
            if day_records:
                for session in day_records:
                    total_dr += session.get("distraction_ratio", 0)
                total_dr /= len(day_records)

            # 获取top活动
            top_activities = []
            for session in day_records:
                for activity in session.get("activities", [])[:3]:
                    top_activities.append({
                        "title": activity.get("window_title", "")[:30],
                        "category": activity.get("window_category", "未分类"),
                    })

            daily_data.append(DailyData(
                date=date_str,
                focus_minutes=focus_minutes,
                session_count=len(day_records),
                distraction_ratio=round(total_dr, 2),
                top_activities=top_activities
            ))

        return daily_data

    def generate_analysis_prompt(self, metrics: FocusMetrics, daily_data: List[DailyData]) -> str:
        """生成AI分析提示词"""
        # 格式化每日数据
        daily_summary = []
        for day in daily_data:
            hours = day.focus_minutes // 60
            mins = day.focus_minutes % 60
            time_str = f"{hours}小时{mins}分钟" if hours > 0 else f"{mins}分钟"
            daily_summary.append(
                f"- {day.date}: {time_str}, {day.session_count}个会话, 分心比例 {day.distraction_ratio*100:.0f}%"
            )

        # 格式化分心应用
        distracting_apps = "\n".join([
            f"  - {app[0]}: {app[1]}分钟"
            for app in metrics.distracting_apps
        ]) if metrics.distracting_apps else "  无"

        # 格式化分类
        categories = "\n".join([
            f"  - {cat}: {int(dur)}分钟"
            for cat, dur in sorted(
                metrics.category_distribution.items(),
                key=lambda x: x[1],
                reverse=True
            )[:5]
        ]) if metrics.category_distribution else "  无"

        prompt = f"""你是一个专注力分析助手。请分析以下番茄钟应用的用户专注数据，并给出专业的专注力改进建议。

## 用户专注数据（最近7天）

### 总体统计
- 总专注时间: {metrics.total_focus_minutes}分钟（约{metrics.total_focus_minutes/60:.1f}小时）
- 总专注会话数: {metrics.total_sessions}次
- 平均每次会话时长: {metrics.average_session_length:.1f}分钟
- 平均分心比例: {metrics.average_distraction_ratio*100:.1f}%
- 窗口切换次数: {metrics.total_window_switches}次
- 生产效率评分: {metrics.productivity_score:.1f}/100

### 时段分析
- 上午时段(6-12点): {metrics.morning_focus_pct}%
- 下午时段(12-18点): {metrics.afternoon_focus_pct}%
- 晚间时段(18-24点): {metrics.evening_focus_pct}%

### 分类应用时间分布
{categories}

### 最常导致分心的应用/网站
{distracting_apps}

### 每日详情
{chr(10).join(daily_summary)}

## 请分析并给出以下建议

1. **专注力总体评价**: 总结用户当前的专注状态
2. **主要问题分析**: 识别导致分心的主要因素
3. **时间管理建议**: 最佳的专注时间段建议
4. **应用管理建议**: 如何处理分心应用
5. **具体改进计划**: 3个可操作的改��建议

请用简洁、专业的中文回复，结构清晰。"""
        return prompt

    def analyze(self, days: int = 7) -> str:
        """
        执行AI分析
        :param days: 分析天数
        :return: 分析报告文本
        """
        if not self.client:
            return self._generate_simple_report(days)

        try:
            metrics = self.calculate_metrics(days)
            daily_data = self.get_daily_data(days)
            prompt = self.generate_analysis_prompt(metrics, daily_data)

            # 根据不同提供商调用API
            if self.provider == "kimi" or self.provider == "openai":
                # Kimi 和 OpenAI 使用相同的调用方式
                response = self.client.chat.completions.create(
                    model=self.model_name,
                    max_tokens=2000,
                    messages=[{
                        "role": "user",
                        "content": prompt
                    }]
                )
                return response.choices[0].message.content

            else:
                # Anthropic (Claude)
                response = self.client.messages.create(
                    model="claude-sonnet-4-20250529",
                    max_tokens=2000,
                    messages=[{
                        "role": "user",
                        "content": prompt
                    }]
                )
                return response.content[0].text

        except Exception as e:
            print(f"AI分析失败: {e}")
            return self._generate_simple_report(days)

    def _generate_simple_report(self, days: int = 7) -> str:
        """生成简单报告（当API不可用时）"""
        metrics = self.calculate_metrics(days)
        daily_data = self.get_daily_data(days)

        report = f"""# 专注力分析报告

## 总体统计
- 总专注时间: {metrics.total_focus_minutes}分钟（约{metrics.total_focus_minutes/60:.1f}小时）
- 总专注会话数: {metrics.total_sessions}次
- 平均每次会话时长: {metrics.average_session_length:.1f}分钟
- 平均分心比例: {metrics.average_distraction_ratio*100:.1f}%
- 窗口切换次数: {metrics.total_window_switches}次
- 生产效率评分: {metrics.productivity_score:.1f}/100

## 时段分析
- 上午时段(6-12点): {metrics.morning_focus_pct}%
- 下午时段(12-18点): {metrics.afternoon_focus_pct}%
- 晚间时段(18-24点): {metrics.evening_focus_pct}%

## 分心应用排行
"""
        for i, app in enumerate(metrics.distracting_apps, 1):
            report += f"{i}. {app[0]}: {app[1]}分钟\n"

        report += "\n## 每日详情\n"
        for day in daily_data:
            hours = day.focus_minutes // 60
            mins = day.focus_minutes % 60
            time_str = f"{hours}小时{mins}分钟" if hours > 0 else f"{mins}分钟"
            report += f"- {day.date}: {time_str}, {day.session_count}个会话\n"

        report += """
---

提示: 配置ANTHROPIC_API_KEY环境变量可获取更详细的AI分析建议。
"""

        return report


def main():
    """主函数 - 用于测试"""
    analyzer = AIFocusAnalyzer()

    # 检查数据是否存在
    records = analyzer.load_activity_records()
    stats = analyzer.load_stats()

    if not records and not stats:
        print("暂无足够的数据进行分析，请先使用番茄钟进行一些专注会话。")
        return

    print("开始分析专注数据...")
    report = analyzer.analyze(days=7)
    print("\n" + "="*50)
    print(report)


if __name__ == "__main__":
    main()