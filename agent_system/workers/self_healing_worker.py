"""
self_healing_worker.py
----------------------
OntoAgent LLM Agent 编排平台 —— 编译错误自我修复 Worker。

职责：
  当 Verification Agent 检测到 Maven 编译失败时，解析编译错误日志，
  定位报错的 Java 文件和行号，读取文件内容并调用大语言模型生成修复后的代码，
  写回磁盘。支持最多 3 次重试，形成编译-修复闭环。

降级策略：
  当 OPENAI_API_KEY 未设置或为 mock 时，跳过修复过程。
"""

import os
import re
from pathlib import Path
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from agent_system.graph_state import GraphState

def apply_self_healing(state: GraphState) -> dict:
    """
    Self-Healing Agent: 根据 Maven 编译报错日志，自动定位文件并调用大模型进行修复。
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key or api_key == "mock":
        print("⚠️ OPENAI_API_KEY 未设置或为 mock，跳过 Self-Healing。")
        return {"success": False}

    project_dir = state.get("project_dir")
    stdout = state.get("verification_stdout", "")
    if not project_dir or not stdout:
        return {"success": False}

    project_path = Path(project_dir)
    repair_attempts_list = state.get("repair_attempts", [])
    repair_count = len(repair_attempts_list)
    print(f"DEBUG: apply_self_healing called with count={repair_count}")
    if repair_count >= 3:
        print("⚠️ 已达到最大自愈尝试次数 (3次)，停止自愈。")
        return {"success": False}

    # 1. 解析 Maven 报错，提取文件路径和错误信息
    # 匹配模式 e.g.: [ERROR] /path/to/File.java:[line,col] message
    error_pattern = re.compile(r"\[ERROR\] (.*?\.java):\[(\d+),(\d+)\] (.*)")
    errors_by_file = {}
    
    for line in stdout.splitlines():
        match = error_pattern.search(line)
        if match:
            file_path_str, line_num, col_num, message = match.groups()
            # 转换为绝对路径（处理 Windows/Linux 路径差异）
            abs_path = Path(file_path_str)
            if not abs_path.is_absolute():
                abs_path = project_path / file_path_str
            
            path_key = str(abs_path)
            if path_key not in errors_by_file:
                errors_by_file[path_key] = []
            errors_by_file[path_key].append(f"Line {line_num}: {message}")

    if not errors_by_file:
        print("✅ 未解析到具体的 Java 编译错误，无需自愈。")
        return {"success": True}

    # 2. 准备全局上下文 (Domain/Rule/Repository)
    base_pkg_dir = project_path / "src" / "main" / "java" / "com" / "example" / "demo"
    project_context = ""
    for folder in ["entity", "service", "repository", "controller", "config"]:
        folder_dir = base_pkg_dir / folder
        if folder_dir.exists():
            for df in folder_dir.rglob("*.java"):
                project_context += f"\n--- {folder}/{df.name} ---\n{df.read_text(encoding='utf-8')}\n"

    llm = ChatOpenAI(
        model=os.environ.get("LLM_MODEL", "gpt-4o-mini"),
        api_key=api_key,
        base_url=os.environ.get("OPENAI_API_BASE"),
        temperature=0
    )

    modified_count = 0
    for file_path_str, error_list in errors_by_file.items():
        java_file = Path(file_path_str)
        if not java_file.exists():
            continue

        print(f"🔧 正在自愈修复文件: {java_file.name} ...")
        content = java_file.read_text(encoding="utf-8")
        error_context = "\n".join(error_list)

        system_prompt = (
            "你是一个专业的 Java 诊断与修复专家。你的任务是修复 Maven 编译错误。\n"
            "以下是本系统的全局架构上下文，供你参考正确的类名、方法名和类型定义：\n"
            f"{project_context}\n\n"
            "任务指令：\n"
            "1. 阅读受损的 Java 源码。\n"
            "2. 根据提供的 Maven 错误日志，准确定位并修复代码中的语法错误、类型不匹配、变量名错误或缺失的 import。\n"
            "3. 保持代码原有的业务逻辑和方法签名不变。\n"
            "4. 仅输出修复后的完整 Java 文件内容，不要输出任何解释，不要 Markdown 格式。"
        )

        human_message = (
            f"--- Maven 错误日志 ---\n{error_context}\n\n"
            f"--- 原始 Java 源码 ---\n{content}\n"
        )

        try:
            response = llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=human_message)
            ])
            
            new_content = response.content.strip()
            # 清洗 markdown
            if new_content.startswith("```java"):
                new_content = new_content[7:]
            if new_content.startswith("```"):
                new_content = new_content[3:]
            if new_content.endswith("```"):
                new_content = new_content[:-3]
                
            java_file.write_text(new_content.strip() + "\n", encoding="utf-8")
            modified_count += 1
        except Exception as e:
            print(f"❌ 修复文件 {java_file.name} 失败: {e}")

    return {
        "repair_attempts": [1],
        "success": modified_count > 0,
        "errors": [] # 清空之前的错误，准备进入下一轮 verify
    }
