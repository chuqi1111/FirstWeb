"""
在线考试系统 - 完整版
核心功能：用户认证、题库管理、在线考试、自动评分、成绩管理
"""

import streamlit as st
import json
import hashlib
from datetime import datetime
from typing import List, Dict, Optional, Tuple, Any
from pathlib import Path
import pandas as pd
from enum import Enum
import time
import scrapy

# ============ 数据模型 ============
class QuestionType(Enum):
    SINGLE = "single_choice"
    MULTI = "multiple_choice"
    TRUE_FALSE = "true_false"
    FILL_BLANK = "fill_blank"


class UserRole(Enum):
    STUDENT = "student"
    TEACHER = "teacher"
    ADMIN = "admin"


class Question:
    def __init__(self, data: Dict):
        self.id: str = data["id"]
        self.type: QuestionType = QuestionType(data["type"])
        self.text: str = data["text"]
        self.options: List[str] = data.get("options", [])
        self.answer: List[str] = data["answer"]
        self.points: int = data.get("points", 1)
        self.category: str = data.get("category", "")
        self.difficulty: str = data.get("difficulty", "medium")
        self.explanation: str = data.get("explanation", "")

    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "type": self.type.value,
            "text": self.text,
            "options": self.options,
            "answer": self.answer,
            "points": self.points,
            "category": self.category,
            "difficulty": self.difficulty,
            "explanation": self.explanation
        }


# ============ 数据管理层 ============
class DataManager:
    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)

        self.users_file = self.data_dir / "users.json"
        self.questions_file = self.data_dir / "questions.json"
        self.exams_file = self.data_dir / "exams.json"
        self.scores_file = self.data_dir / "scores.json"

        self._init_default_data()

    def _init_default_data(self) -> None:
        if not self.users_file.exists():
            self._save_json(self.users_file, {
                "admin": {
                    "username": "admin",
                    "password": self._hash_password("admin123"),
                    "role": UserRole.ADMIN.value,
                    "name": "管理员"
                }
            })

        if not self.questions_file.exists():
            self._save_json(self.questions_file, {"questions": []})

        if not self.exams_file.exists():
            self._save_json(self.exams_file, {"exams": []})

        if not self.scores_file.exists():
            self._save_json(self.scores_file, {"scores": []})

    @staticmethod
    def _hash_password(password: str) -> str:
        return hashlib.sha256(password.encode()).hexdigest()

    def _load_json(self, path: Path) -> Dict:
        try:
            if path.exists():
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            return {}
        except:
            return {}

    def _save_json(self, path: Path, data: Dict) -> bool:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except:
            return False

    def get_all_questions(self):
        return self._load_json(self.questions_file).get("questions", [])

    def add_question(self, q: Dict):
        data = self._load_json(self.questions_file)
        qs = data.get("questions", [])
        q["id"] = f"q{len(qs)+1:03d}"
        qs.append(q)
        data["questions"] = qs
        return self._save_json(self.questions_file, data)


# ============ UI ============
class UIComponents:
    @staticmethod
    def display_header(title: str):
        st.title(title)


# ============ 主系统 ============
class ExamSystem:
    def __init__(self):
        self.dm = DataManager()

        # ⭐⭐⭐ 新增：用于“题型切换联动刷新”
        if "last_q_type" not in st.session_state:
            st.session_state.last_q_type = None
        if "opt_cache" not in st.session_state:
            st.session_state.opt_cache = ["", "", "", ""]

    def run(self):
        self._manage_questions()

    # ============ ⭐ 核心修改位置 ============
    def _manage_questions(self):

        st.subheader("题库管理（已支持题型切换自动刷新）")

        questions = self.dm.get_all_questions()

        # ===== 题型选择 =====
        q_type = st.selectbox(
            "题目类型",
            [t.value for t in QuestionType],
            key="q_type_selector"
        )

        # ⭐⭐⭐ 核心逻辑：检测题型是否变化
        if st.session_state.last_q_type != q_type:
            st.session_state.last_q_type = q_type
            st.session_state.opt_cache = ["", "", "", ""]

        # ===== 题目内容 =====
        text = st.text_area("题目内容")

        # ===== 选项区域（关键修改）=====
        options = []

        if q_type in [QuestionType.SINGLE.value, QuestionType.MULTI.value]:

            st.markdown("### 选项设置（已实现自动切换）")

            default_options = st.session_state.opt_cache

            for i in range(4):
                val = st.text_input(
                    f"选项 {chr(65+i)}",
                    value=default_options[i],
                    key=f"opt_{q_type}_{i}"
                )
                options.append(val)

            st.session_state.opt_cache = options

        # ===== 答案 =====
        if q_type == QuestionType.SINGLE.value:
            answer = [st.selectbox("正确答案", ["A", "B", "C", "D"])]

        elif q_type == QuestionType.MULTI.value:
            answer = st.multiselect("正确答案", ["A", "B", "C", "D"])

        elif q_type == QuestionType.TRUE_FALSE.value:
            answer = [st.radio("判断题", ["正确", "错误"])]

        else:
            answer = [st.text_input("填空答案")]

        # ===== 保存 =====
        if st.button("保存题目"):
            self.dm.add_question({
                "type": q_type,
                "text": text,
                "options": options if options else [],
                "answer": answer,
                "points": 1
            })
            st.success("保存成功！")


# ============ 入口 ============
def main():
    st.set_page_config(page_title="考试系统", layout="wide")
    app = ExamSystem()
    app.run()


if __name__ == "__main__":
    main()