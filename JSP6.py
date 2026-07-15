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
    """严谨的数据管理，所有操作都有异常处理"""

    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)

        self.users_file = self.data_dir / "users.json"
        self.questions_file = self.data_dir / "questions.json"
        self.exams_file = self.data_dir / "exams.json"
        self.scores_file = self.data_dir / "scores.json"

        self._init_default_data()

    def _init_default_data(self) -> None:
        """初始化默认数据"""
        if not self.users_file.exists():
            default_users = {
                "admin": {
                    "username": "admin",
                    "password": self._hash_password("admin123"),
                    "role": UserRole.ADMIN.value,
                    "name": "管理员"
                },
                "teacher": {
                    "username": "teacher",
                    "password": self._hash_password("teacher123"),
                    "role": UserRole.TEACHER.value,
                    "name": "樊勇老师"
                },
                "student": {
                    "username": "student",
                    "password": self._hash_password("student123"),
                    "role": UserRole.STUDENT.value,
                    "name": "陈同学",
                    "student_id": "240200044"
                }
            }
            self._save_json(self.users_file, default_users)

        if not self.questions_file.exists():
            self._create_sample_questions()

        if not self.exams_file.exists():
            self._create_sample_exam()

        if not self.scores_file.exists():
            self._save_json(self.scores_file, {"scores": []})

    def _create_sample_questions(self) -> None:
        """创建示例题目"""
        questions = [
            {
                "id": "q001",
                "type": QuestionType.SINGLE.value,
                "text": "Python中定义函数的关键字是？",
                "options": ["def", "function", "define", "func"],
                "answer": ["A"],
                "points": 2,
                "category": "Python基础",
                "difficulty": "easy",
                "explanation": "Python使用def关键字定义函数"
            },
            {
                "id": "q002",
                "type": QuestionType.MULTI.value,
                "text": "下列哪些是Python数据类型？",
                "options": ["int", "string", "list", "dict"],
                "answer": ["A", "C", "D"],
                "points": 3,
                "category": "Python基础",
                "difficulty": "medium",
                "explanation": "string在Python中是str，不是string"
            }
        ]
        self._save_json(self.questions_file, {"questions": questions})

    def _create_sample_exam(self) -> None:
        """创建示例考试"""
        exam = {
            "id": "exam001",
            "title": "Python基础知识测试",
            "description": "测试Python基础语法掌握情况",
            "duration_minutes": 30,
            "total_points": 5,
            "passing_score": 60,
            "question_ids": ["q001", "q002"],
            "is_active": True,
            "created_at": datetime.now().isoformat()
        }
        self._save_json(self.exams_file, {"exams": [exam]})

    @staticmethod
    def _hash_password(password: str) -> str:
        """安全的密码哈希"""
        return hashlib.sha256(password.encode()).hexdigest()

    def _load_json(self, filepath: Path) -> Dict:
        """安全加载JSON"""
        try:
            if filepath.exists():
                with open(filepath, 'r', encoding='utf-8') as f:
                    return json.load(f)
            return {}
        except (json.JSONDecodeError, IOError):
            return {}

    def _save_json(self, filepath: Path, data: Dict) -> bool:
        """安全保存JSON"""
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except IOError:
            return False

    # ============ 用户操作 ============
    def authenticate_user(self, username: str, password: str) -> Tuple[bool, Optional[Dict]]:
        """用户认证"""
        users = self._load_json(self.users_file)
        user = users.get(username)

        if user and user["password"] == self._hash_password(password):
            return True, user
        return False, None

    def add_user(self, user_data: Dict) -> bool:
        """添加用户"""
        users = self._load_json(self.users_file)

        if user_data["username"] in users:
            return False

        user_data["password"] = self._hash_password(user_data["password"])
        users[user_data["username"]] = user_data
        return self._save_json(self.users_file, users)

    def update_user(self, old_username: str, user_data: Dict) -> bool:
        """更新用户信息（可改用户名，需处理key变更）"""
        users = self._load_json(self.users_file)

        if old_username not in users:
            return False

        new_username = user_data.get("username", old_username)

        # 如果改了用户名且新用户名已存在，拒绝
        if new_username != old_username and new_username in users:
            return False

        # 保留原密码（除非显式传入新密码）
        old_user = users[old_username]
        if "password" in user_data and user_data["password"]:
            user_data["password"] = self._hash_password(user_data["password"])
        else:
            user_data["password"] = old_user["password"]

        # 删除旧key，插入新数据
        del users[old_username]
        users[new_username] = user_data
        return self._save_json(self.users_file, users)

    def delete_user(self, username: str) -> bool:
        """删除用户"""
        users = self._load_json(self.users_file)

        if username not in users:
            return False

        del users[username]
        return self._save_json(self.users_file, users)

    # ============ 题目操作 ============
    def get_all_questions(self) -> List[Dict]:
        """获取所有题目"""
        data = self._load_json(self.questions_file)
        return data.get("questions", [])

    def get_question_by_id(self, question_id: str) -> Optional[Dict]:
        """根据ID获取题目"""
        questions = self.get_all_questions()
        for q in questions:
            if q["id"] == question_id:
                return q
        return None

    def add_question(self, question: Dict) -> bool:
        """添加题目"""
        data = self._load_json(self.questions_file)
        questions = data.get("questions", [])

        # 生成唯一ID
        if "id" not in question:
            question["id"] = f"q{len(questions) + 1:03d}"

        questions.append(question)
        data["questions"] = questions
        return self._save_json(self.questions_file, data)

    def update_question(self, question_id: str, question_data: Dict) -> bool:
        """更新题目"""
        data = self._load_json(self.questions_file)
        questions = data.get("questions", [])

        for i, q in enumerate(questions):
            if q["id"] == question_id:
                questions[i] = question_data
                data["questions"] = questions
                return self._save_json(self.questions_file, data)
        return False

    def delete_question(self, question_id: str) -> bool:
        """删除题目"""
        data = self._load_json(self.questions_file)
        questions = data.get("questions", [])

        new_questions = [q for q in questions if q["id"] != question_id]
        if len(new_questions) < len(questions):
            data["questions"] = new_questions
            return self._save_json(self.questions_file, data)
        return False

    # ============ 考试操作 ============
    def get_active_exams(self) -> List[Dict]:
        """获取活跃考试"""
        data = self._load_json(self.exams_file)
        exams = data.get("exams", [])
        return [exam for exam in exams if exam.get("is_active", False)]

    def get_exam_by_id(self, exam_id: str) -> Optional[Dict]:
        """根据ID获取考试"""
        data = self._load_json(self.exams_file)
        for exam in data.get("exams", []):
            if exam["id"] == exam_id:
                return exam
        return None

    def add_exam(self, exam: Dict) -> bool:
        """添加考试"""
        data = self._load_json(self.exams_file)
        exams = data.get("exams", [])

        if "id" not in exam:
            exam["id"] = f"exam{len(exams) + 1:03d}"
            exam["created_at"] = datetime.now().isoformat()

        exams.append(exam)
        data["exams"] = exams
        return self._save_json(self.exams_file, data)

    def get_all_exams(self) -> List[Dict]:
        """获取所有考试"""
        data = self._load_json(self.exams_file)
        return data.get("exams", [])

    def update_exam(self, exam_id: str, exam_data: Dict) -> bool:
        """更新考试"""
        data = self._load_json(self.exams_file)
        exams = data.get("exams", [])

        for i, exam in enumerate(exams):
            if exam["id"] == exam_id:
                exam_data["id"] = exam_id
                exams[i] = exam_data
                data["exams"] = exams
                return self._save_json(self.exams_file, data)
        return False

    def delete_exam(self, exam_id: str) -> bool:
        """删除考试"""
        data = self._load_json(self.exams_file)
        exams = data.get("exams", [])

        new_exams = [e for e in exams if e["id"] != exam_id]
        if len(new_exams) < len(exams):
            data["exams"] = new_exams
            return self._save_json(self.exams_file, data)
        return False

    # ============ 成绩操作 ============
    def save_score(self, score: Dict) -> bool:
        """保存成绩"""
        data = self._load_json(self.scores_file)
        scores = data.get("scores", [])

        score["id"] = f"score{len(scores) + 1:03d}"
        score["submitted_at"] = datetime.now().isoformat()
        scores.append(score)
        data["scores"] = scores
        return self._save_json(self.scores_file, data)

    def get_user_scores(self, username: str) -> List[Dict]:
        """获取用户成绩"""
        data = self._load_json(self.scores_file)
        scores = data.get("scores", [])
        return [score for score in scores if score["username"] == username]

    def get_all_scores(self) -> List[Dict]:
        """获取所有成绩"""
        data = self._load_json(self.scores_file)
        return data.get("scores", [])


# ============ 考试引擎 ============
class ExamEngine:
    """严谨的考试引擎，处理组卷和评分"""

    def __init__(self, data_manager: DataManager):
        self.dm = data_manager

    def generate_paper(self, exam_config: Dict) -> Tuple[List[Dict], int]:
        """生成试卷"""
        all_questions = self.dm.get_all_questions()

        # 筛选题目
        selected_ids = exam_config.get("question_ids", [])
        selected_questions = [
            q for q in all_questions
            if q["id"] in selected_ids
        ]

        # 计算总分
        total_points = sum(q.get("points", 1) for q in selected_questions)

        return selected_questions, total_points

    def grade_answers(self, questions: List[Dict], answers: Dict, username: str, exam_id: str) -> Dict:
        """评分并保存成绩"""
        results = []
        total_points = 0
        earned_points = 0
        detailed_results = []

        for i, q in enumerate(questions):
            q_points = q.get("points", 1)
            correct_ans = q["answer"]
            user_ans = answers.get(str(i), [])

            if isinstance(user_ans, str):
                user_ans = [user_ans]

            total_points += q_points

            # 根据题型评分
            q_type = q["type"]
            is_correct = False
            user_answer_text = ""
            correct_answer_text = ""

            if q_type == QuestionType.SINGLE.value:
                # 单选题：比较选项字母
                is_correct = user_ans and user_ans[0] in correct_ans
                user_answer_text = user_ans[0] if user_ans else "未作答"
                correct_answer_text = correct_ans[0]
            elif q_type == QuestionType.MULTI.value:
                # 多选题：比较选项字母集合
                user_set = set(user_ans)
                correct_set = set(correct_ans)
                is_correct = user_set == correct_set
                user_answer_text = ", ".join(sorted(user_ans)) if user_ans else "未作答"
                correct_answer_text = ", ".join(sorted(correct_ans))
            elif q_type == QuestionType.TRUE_FALSE.value:
                is_correct = user_ans and user_ans[0] == correct_ans[0]
                user_answer_text = user_ans[0] if user_ans else "未作答"
                correct_answer_text = correct_ans[0]
            else:  # 填空题
                # 填空题：不区分大小写，允许部分匹配
                if user_ans and user_ans[0].strip():
                    user_answer = user_ans[0].strip().lower()
                    is_correct = any(
                        correct.lower() in user_answer or user_answer in correct.lower()
                        for correct in correct_ans
                    )
                user_answer_text = user_ans[0] if user_ans and user_ans[0] else "未作答"
                correct_answer_text = ", ".join(correct_ans)

            q_earned = q_points if is_correct else 0
            earned_points += q_earned

            results.append({
                "question_id": q["id"],
                "is_correct": is_correct,
                "points": q_points,
                "earned": q_earned
            })

            detailed_results.append({
                "question_id": q["id"],
                "question_text": q["text"],
                "question_type": q_type,
                "user_answer": user_answer_text,
                "correct_answer": correct_answer_text,
                "is_correct": is_correct,
                "points": q_points,
                "earned": q_earned,
                "explanation": q.get("explanation", "")
            })

        score_percent = (earned_points / total_points * 100) if total_points > 0 else 0

        # 保存成绩
        score_data = {
            "exam_id": exam_id,
            "username": username,
            "score": round(score_percent, 1),
            "total_points": total_points,
            "earned_points": earned_points,
            "detailed_results": detailed_results,
            "is_passed": score_percent >= 60
        }
        self.dm.save_score(score_data)

        return {
            "total_points": total_points,
            "earned_points": earned_points,
            "score_percent": round(score_percent, 1),
            "results": results,
            "detailed_results": detailed_results,
            "is_passed": score_percent >= 60
        }


# ============ 界面组件 ============
class UIComponents:
    """可复用的UI组件"""

    @staticmethod
    def display_header(title: str) -> None:
        """显示页面标题"""
        st.markdown(f"""
        <style>
            .main-header {{
                font-size: 2.5rem;
                color: #2c3e50;
                text-align: center;
                margin-bottom: 2rem;
                font-weight: bold;
            }}
            .metric-card {{
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                border-radius: 10px;
                padding: 20px;
                color: white;
                text-align: center;
                margin: 10px 0;
            }}
            .question-container {{
                background-color: #f8f9fa;
                border-radius: 10px;
                padding: 20px;
                margin-bottom: 20px;
                border-left: 5px solid #007bff;
            }}
            .correct-answer {{
                color: #28a745;
                font-weight: bold;
            }}
            .wrong-answer {{
                color: #dc3545;
                font-weight: bold;
            }}
        </style>
        <h1 class="main-header">{title}</h1>
        """, unsafe_allow_html=True)

    @staticmethod
    def display_question(question: Dict, index: int, show_answer: bool = False) -> Any:
        """显示题目"""
        with st.container():
            st.markdown(f'<div class="question-container">', unsafe_allow_html=True)

            st.markdown(f"**{index + 1}. {question['text']}** ({question.get('points', 1)}分)")

            q_type = question["type"]
            options = question.get("options", [])

            if show_answer:
                # 显示正确答案
                correct_answer = question["answer"]
                if q_type == QuestionType.SINGLE.value:
                    st.success(f"正确答案: {', '.join(correct_answer)}")
                elif q_type == QuestionType.MULTI.value:
                    st.success(f"正确答案: {', '.join(sorted(correct_answer))}")
                elif q_type == QuestionType.TRUE_FALSE.value:
                    st.success(f"正确答案: {correct_answer[0]}")
                else:  # 填空题
                    st.success(f"正确答案: {', '.join(correct_answer)}")

                if question.get("explanation"):
                    st.info(f"解析: {question['explanation']}")

            if q_type == QuestionType.SINGLE.value:
                # 单选题：显示A、B、C、D选项
                option_letters = ["A", "B", "C", "D", "E", "F"][:len(options)]
                display_options = [f"{letter}. {option}" for letter, option in zip(option_letters, options)]
                selected = st.radio("选择答案:", display_options, key=f"q_{index}")
                if selected:
                    selected_letter = selected.split(".")[0]
                    return selected_letter
            elif q_type == QuestionType.MULTI.value:
                # 多选题：显示A、B、C、D选项
                option_letters = ["A", "B", "C", "D", "E", "F"][:len(options)]
                display_options = [f"{letter}. {option}" for letter, option in zip(option_letters, options)]
                selected = st.multiselect("选择答案:", display_options, key=f"q_{index}")
                if selected:
                    selected_letters = [s.split(".")[0] for s in selected]
                    return selected_letters
            elif q_type == QuestionType.TRUE_FALSE.value:
                return st.radio("判断:", ["正确", "错误"], key=f"q_{index}")
            else:  # 填空题
                return st.text_input("填写答案:", key=f"q_{index}")

            st.markdown('</div>', unsafe_allow_html=True)
            return None


# ============ 主应用 ============
class ExamSystem:
    """主应用类"""

    def __init__(self):
        self.dm = DataManager()
        self.engine = ExamEngine(self.dm)
        self.ui = UIComponents()

        # 初始化session state
        if "user" not in st.session_state:
            st.session_state.user = None
        if "current_exam" not in st.session_state:
            st.session_state.current_exam = None
        if "exam_start_time" not in st.session_state:
            st.session_state.exam_start_time = None
        if "exam_answers" not in st.session_state:
            st.session_state.exam_answers = {}
        if "exam_submitted" not in st.session_state:
            st.session_state.exam_submitted = False
        if "exam_result" not in st.session_state:
            st.session_state.exam_result = None
        if "editing_question" not in st.session_state:
            st.session_state.editing_question = None

    def run(self) -> None:
        """运行应用"""
        if not st.session_state.user:
            self._show_login()
        else:
            self._show_dashboard()

    def _show_login(self) -> None:
        """显示登录页面"""
        self.ui.display_header("📚 Stewie陈的在线考试系统")

        with st.form("login_form"):
            username = st.text_input("用户名")
            password = st.text_input("密码", type="password")

            col1, col2 = st.columns(2)
            with col1:
                login_btn = st.form_submit_button("登录", use_container_width=True, type="primary")
            with col2:
                register_btn = st.form_submit_button("注册", use_container_width=True)

            if login_btn and username and password:
                success, user = self.dm.authenticate_user(username, password)
                if success:
                    st.session_state.user = user
                    st.success("登录成功！")
                    time.sleep(0.5)
                    st.rerun()
                else:
                    st.error("用户名或密码错误")

            if register_btn:
                self._show_register()

    def _show_register(self) -> None:
        """显示注册表单"""
        with st.form("register_form"):
            st.subheader("新用户注册")

            username = st.text_input("用户名")
            password = st.text_input("密码", type="password")
            confirm_pw = st.text_input("确认密码", type="password")
            name = st.text_input("姓名")
            role = st.selectbox("角色", ["student", "teacher"])

            if st.form_submit_button("注册", type="primary"):
                if not username or not password:
                    st.error("用户名和密码不能为空")
                elif password != confirm_pw:
                    st.error("两次密码不一致")
                else:
                    user_data = {
                        "username": username,
                        "password": password,
                        "name": name,
                        "role": role
                    }

                    if self.dm.add_user(user_data):
                        st.success("注册成功！请登录")
                    else:
                        st.error("用户名已存在")

    def _show_dashboard(self) -> None:
        """显示仪表板"""
        user = st.session_state.user
        role = user["role"]

        # 侧边栏：用户信息 + 退出登录
        with st.sidebar:
            role_name = {
                UserRole.STUDENT.value: "学生",
                UserRole.TEACHER.value: "教师",
                UserRole.ADMIN.value: "管理员"
            }.get(role, role)
            st.markdown(f"**{user.get('name', '')}**")
            st.caption(f"角色: {role_name}")
            st.divider()
            if st.button("退出登录", use_container_width=True):
                # 清空所有会话状态
                for key in list(st.session_state.keys()):
                    del st.session_state[key]
                st.rerun()

        if role == UserRole.STUDENT.value:
            self._show_student_dashboard()
        elif role == UserRole.TEACHER.value:
            self._show_teacher_dashboard()
        else:
            self._show_admin_dashboard()

    def _show_student_dashboard(self) -> None:
        """学生仪表板"""
        self.ui.display_header(f"👨‍🎓 学生中心 - {st.session_state.user['name']}")

        tab1, tab2, tab3 = st.tabs(["📝 参加考试", "📊 我的成绩", "📋 查看题库"])

        with tab1:
            self._show_exam_list()

        with tab2:
            self._show_student_scores()

        with tab3:
            self._show_question_bank_for_student()

    def _show_question_bank_for_student(self) -> None:
        """学生查看题库"""
        st.subheader("题库浏览")

        questions = self.dm.get_all_questions()

        if not questions:
            st.info("题库为空")
            return

        # 分类筛选
        categories = list(set(q.get("category", "未分类") for q in questions))
        selected_category = st.selectbox("选择分类", ["全部"] + categories)

        # 难度筛选
        difficulties = ["全部", "easy", "medium", "hard"]
        selected_difficulty = st.selectbox("选择难度", difficulties)

        # 过滤题目
        filtered_questions = questions
        if selected_category != "全部":
            filtered_questions = [q for q in filtered_questions if q.get("category") == selected_category]
        if selected_difficulty != "全部":
            filtered_questions = [q for q in filtered_questions if q.get("difficulty") == selected_difficulty]

        st.write(f"找到 {len(filtered_questions)} 道题目")

        # 显示题目
        for i, question in enumerate(filtered_questions):
            with st.expander(f"{i + 1}. {question['text'][:50]}..."):
                self.ui.display_question(question, i, show_answer=True)

    def _show_exam_list(self) -> None:
        """显示考试列表"""
        exams = self.dm.get_active_exams()

        if not exams:
            st.info("当前没有可参加的考试")
            return

        for exam in exams:
            with st.container():
                col1, col2, col3 = st.columns([3, 2, 1])

                with col1:
                    st.subheader(exam["title"])
                    st.caption(exam.get("description", ""))

                with col2:
                    st.text(f"⏱️ 时长: {exam['duration_minutes']}分钟")
                    st.text(f"📊 总分: {exam['total_points']}分")
                    st.text(f"✅ 及格: {exam['passing_score']}%")

                with col3:
                    if st.button("开始考试", key=f"start_{exam['id']}", use_container_width=True):
                        st.session_state.current_exam = exam
                        st.session_state.exam_start_time = datetime.now()
                        st.session_state.exam_answers = {}
                        st.session_state.exam_submitted = False
                        st.session_state.exam_result = None
                        st.rerun()

                st.divider()

    def _show_teacher_dashboard(self) -> None:
        """教师仪表板"""
        self.ui.display_header(f"👨‍🏫 教师中心 - {st.session_state.user['name']}")

        tab1, tab2, tab3, tab4 = st.tabs(["📋 题库管理", "📝 创建考试", "📊 成绩管理", "👥 学生管理"])

        with tab1:
            self._manage_questions()

        with tab2:
            self._create_exam()

        with tab3:
            self._manage_scores()

        with tab4:
            self._manage_students()

    def _manage_students(self) -> None:
        """学生管理 - 完整增删改查"""
        st.subheader("学生管理")

        # =========================
        # Session State 初始化
        # =========================
        if "editing_student" not in st.session_state:
            st.session_state.editing_student = None

        # 获取所有学生用户
        users = self.dm._load_json(self.dm.users_file)
        students = {k: v for k, v in users.items() if v.get("role") == "student"}

        # =========================
        # 统计与列表
        # =========================
        st.write(f"共有 **{len(students)}** 名学生")

        if students:
            student_data = []
            for username, student in students.items():
                student_data.append({
                    "学号": student.get("student_id", "未设置"),
                    "姓名": student.get("name", "未知"),
                    "用户名": username,
                })

            st.dataframe(pd.DataFrame(student_data), use_container_width=True)

            # =========================
            # 学生详情卡片区（改 & 删）
            # =========================
            st.markdown("### 学生详情与编辑")

            for username, student in students.items():
                with st.expander(
                    f"{student.get('name', '未知')} "
                    f"({student.get('student_id', '无学号')})"
                ):
                    edit_key = f"edit_stu_{username}"
                    is_editing = st.session_state.editing_student == username

                    if is_editing:
                        # -------- 编辑模式 --------
                        with st.form(f"edit_form_{username}"):
                            new_name = st.text_input(
                                "姓名", value=student.get("name", ""),
                                key=f"ed_name_{username}"
                            )
                            new_student_id = st.text_input(
                                "学号", value=student.get("student_id", ""),
                                key=f"ed_sid_{username}"
                            )
                            new_username = st.text_input(
                                "用户名", value=username,
                                key=f"ed_uname_{username}"
                            )
                            new_password = st.text_input(
                                "新密码（留空则不修改）", type="password",
                                key=f"ed_pw_{username}"
                            )

                            col1, col2 = st.columns(2)
                            with col1:
                                save_btn = st.form_submit_button(
                                    "保存修改", type="primary"
                                )
                            with col2:
                                cancel_btn = st.form_submit_button("取消")

                            if cancel_btn:
                                st.session_state.editing_student = None
                                st.rerun()

                            if save_btn:
                                if not new_name or not new_username:
                                    st.error("姓名和用户名不能为空")
                                else:
                                    update_data = {
                                        "username": new_username,
                                        "name": new_name,
                                        "student_id": new_student_id,
                                        "role": "student",
                                    }
                                    if new_password:
                                        update_data["password"] = new_password

                                    if self.dm.update_user(username, update_data):
                                        st.success("修改成功！")
                                        st.session_state.editing_student = None
                                        st.rerun()
                                    else:
                                        st.error("保存失败（用户名可能已存在）")

                    else:
                        # -------- 查看模式 --------
                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.write(f"**用户名:** {username}")
                            st.write(f"**姓名:** {student.get('name', '未知')}")
                        with col2:
                            st.write(f"**学号:** {student.get('student_id', '未设置')}")
                            st.write(f"**角色:** {student.get('role', 'student')}")
                        with col3:
                            if st.button("编辑", key=f"btn_edit_{username}"):
                                st.session_state.editing_student = username
                                st.rerun()

                            if st.button("删除", key=f"btn_del_{username}", type="secondary"):
                                if self.dm.delete_user(username):
                                    st.success(f"已删除学生: {student.get('name', username)}")
                                    st.rerun()
                                else:
                                    st.error("删除失败")

        else:
            st.info("暂无学生用户，请在下方添加")

        # =========================
        # 添加新学生（增）
        # =========================
        st.divider()
        with st.expander("添加新学生", expanded=not students):
            with st.form("add_student_form"):
                username = st.text_input("用户名")
                password = st.text_input("密码", type="password")
                name = st.text_input("姓名")
                student_id = st.text_input("学号")

                if st.form_submit_button("添加学生", type="primary"):
                    if not username or not password or not name:
                        st.error("用户名、密码和姓名不能为空")
                    else:
                        user_data = {
                            "username": username,
                            "password": password,
                            "name": name,
                            "student_id": student_id,
                            "role": "student"
                        }
                        if self.dm.add_user(user_data):
                            st.success("学生添加成功！")
                            st.rerun()
                        else:
                            st.error("用户名已存在")

    def _manage_questions(self) -> None:
        """题库管理 - 支持编辑回显、类型切换清空、选择题选项保留"""

        st.subheader("题库管理")

        questions = self.dm.get_all_questions()

        # =========================
        # 题目列表
        # =========================
        if questions:
            st.write(f"当前共有 {len(questions)} 道题目")

            for i, question in enumerate(questions):
                with st.expander(f"{i + 1}. {question['text'][:50]}..."):
                    col1, col2 = st.columns([3, 1])

                    with col1:
                        st.write(f"类型：{question['type']}")
                        st.write(f"分值：{question.get('points', 1)}")
                        st.write(f"答案：{question['answer']}")

                    with col2:
                        if st.button("编辑", key=f"edit_{question['id']}"):
                            st.session_state.editing_question = question
                            st.rerun()

                        if st.button("删除", key=f"delete_{question['id']}"):
                            if self.dm.delete_question(question["id"]):
                                st.success("删除成功")
                                st.rerun()
        else:
            st.info("题库为空")

        st.divider()

        # =========================
        # Session State 初始化
        # =========================
        if "editing_question" not in st.session_state:
            st.session_state.editing_question = None
        if "prev_editing_id" not in st.session_state:
            st.session_state.prev_editing_id = None
        if "form_q_type" not in st.session_state:
            st.session_state.form_q_type = QuestionType.SINGLE.value
        if "form_options" not in st.session_state:
            st.session_state.form_options = ["", "", "", ""]
        if "form_text" not in st.session_state:
            st.session_state.form_text = ""
        if "form_category" not in st.session_state:
            st.session_state.form_category = ""
        if "form_difficulty" not in st.session_state:
            st.session_state.form_difficulty = "medium"
        if "form_points" not in st.session_state:
            st.session_state.form_points = 1
        if "form_explanation" not in st.session_state:
            st.session_state.form_explanation = ""
        if "form_answer_single" not in st.session_state:
            st.session_state.form_answer_single = "A"
        if "form_answer_multi" not in st.session_state:
            st.session_state.form_answer_multi = []
        if "form_answer_tf" not in st.session_state:
            st.session_state.form_answer_tf = "正确"
        if "form_answer_blank" not in st.session_state:
            st.session_state.form_answer_blank = ""
        if "form_version" not in st.session_state:
            st.session_state.form_version = 0

        edit_mode = st.session_state.editing_question is not None
        editing_q = st.session_state.editing_question
        current_edit_id = editing_q["id"] if edit_mode else None

        # 类型中文名映射
        type_name_map = {
            QuestionType.SINGLE.value: "单选题",
            QuestionType.MULTI.value: "多选题",
            QuestionType.TRUE_FALSE.value: "判断题",
            QuestionType.FILL_BLANK.value: "填空题"
        }
        choice_types = [QuestionType.SINGLE.value, QuestionType.MULTI.value]

        # =========================
        # 检测编辑目标切换 → 填充表单
        # =========================
        if current_edit_id != st.session_state.prev_editing_id:
            st.session_state.prev_editing_id = current_edit_id
            st.session_state.form_version += 1

            if edit_mode:
                st.session_state.form_q_type = editing_q["type"]
                st.session_state.form_text = editing_q["text"]
                st.session_state.form_category = editing_q.get("category", "")
                st.session_state.form_difficulty = editing_q.get("difficulty", "medium")
                st.session_state.form_points = editing_q.get("points", 1)
                st.session_state.form_explanation = editing_q.get("explanation", "")

                opts = (editing_q.get("options", []) + ["", "", "", ""])[:4]
                st.session_state.form_options = opts

                ans = editing_q.get("answer", [])
                q_t = editing_q["type"]
                if q_t == QuestionType.SINGLE.value:
                    st.session_state.form_answer_single = ans[0] if ans else "A"
                elif q_t == QuestionType.MULTI.value:
                    st.session_state.form_answer_multi = list(ans)
                elif q_t == QuestionType.TRUE_FALSE.value:
                    st.session_state.form_answer_tf = ans[0] if ans else "正确"
                else:
                    st.session_state.form_answer_blank = ans[0] if ans else ""
            else:
                st.session_state.form_q_type = QuestionType.SINGLE.value
                st.session_state.form_text = ""
                st.session_state.form_category = ""
                st.session_state.form_difficulty = "medium"
                st.session_state.form_points = 1
                st.session_state.form_explanation = ""
                st.session_state.form_options = ["", "", "", ""]
                st.session_state.form_answer_single = "A"
                st.session_state.form_answer_multi = []
                st.session_state.form_answer_tf = "正确"
                st.session_state.form_answer_blank = ""

        # =========================
        # 表单区域
        # =========================
        fv = st.session_state.form_version
        st.subheader("编辑题目" if edit_mode else "添加题目")

        if edit_mode:
            st.caption(f"正在编辑: {editing_q['text'][:40]}...")

        # 题目类型选择
        all_types = [t.value for t in QuestionType]
        current_type = st.session_state.form_q_type
        type_index = all_types.index(current_type) if current_type in all_types else 0

        q_type = st.selectbox(
            "题目类型",
            all_types,
            index=type_index,
            format_func=lambda x: type_name_map.get(x, x),
            key=f"q_type_sel_{fv}"
        )

        # =========================
        # 检测用户切换题目类型
        # =========================
        if q_type != st.session_state.form_q_type:
            old_type = st.session_state.form_q_type

            if edit_mode and old_type in choice_types and q_type in choice_types:
                # 编辑模式：选择题之间切换 → 保留选项，清空答案
                pass
            elif edit_mode and old_type in choice_types and q_type not in choice_types:
                # 编辑模式：选择题 → 非选择题 → 清空选项
                st.session_state.form_options = ["", "", "", ""]
            else:
                # 其他所有情况（非编辑模式 / 非选择题→选择题 / 非选择→非选择）→ 全部清空
                st.session_state.form_options = ["", "", "", ""]

            st.session_state.form_q_type = q_type
            st.session_state.form_text = ""
            st.session_state.form_category = st.session_state.form_category if (
                edit_mode and old_type in choice_types and q_type in choice_types
            ) else ""
            st.session_state.form_explanation = st.session_state.form_explanation if (
                edit_mode and old_type in choice_types and q_type in choice_types
            ) else ""
            st.session_state.form_answer_single = "A"
            st.session_state.form_answer_multi = []
            st.session_state.form_answer_tf = "正确"
            st.session_state.form_answer_blank = ""
            st.session_state.form_version += 1
            st.session_state.prev_editing_id = None  # 阻止重新从原题目填充
            st.rerun()

        # =========================
        # 基础字段（版本化 key，确保切换时刷新）
        # =========================
        question_text = st.text_area(
            "题目内容",
            value=st.session_state.form_text,
            key=f"q_text_{fv}"
        )
        st.session_state.form_text = question_text

        category = st.text_input(
            "分类",
            value=st.session_state.form_category,
            key=f"q_cat_{fv}"
        )
        st.session_state.form_category = category

        diff_list = ["easy", "medium", "hard"]
        cur_diff = st.session_state.form_difficulty
        diff_index = diff_list.index(cur_diff) if cur_diff in diff_list else 1

        difficulty = st.selectbox(
            "难度",
            diff_list,
            index=diff_index,
            key=f"q_diff_{fv}"
        )
        st.session_state.form_difficulty = difficulty

        points = st.number_input(
            "分值", 1, 10,
            value=st.session_state.form_points,
            key=f"q_pts_{fv}"
        )
        st.session_state.form_points = points

        explanation = st.text_area(
            "解析",
            value=st.session_state.form_explanation,
            key=f"q_exp_{fv}"
        )
        st.session_state.form_explanation = explanation

        # =========================
        # 选项区域（单选/多选）
        # =========================
        options = []
        if q_type in choice_types:
            st.markdown("### 选项")
            base_opts = (st.session_state.form_options + ["", "", "", ""])[:4]

            for j in range(4):
                val = st.text_input(
                    f"选项 {chr(65 + j)}",
                    value=base_opts[j],
                    key=f"opt_{j}_{fv}"
                )
                options.append(val.strip())

            st.session_state.form_options = options

        # =========================
        # 答案区域（根据题型动态渲染）
        # =========================
        st.markdown("### 答案")
        answer = []

        if q_type == QuestionType.SINGLE.value:
            ans_letters = ["A", "B", "C", "D"]
            cur_ans = st.session_state.form_answer_single
            ans_idx = ans_letters.index(cur_ans) if cur_ans in ans_letters else 0
            answer = [st.radio("正确答案", ans_letters, index=ans_idx, key=f"ans_s_{fv}")]
            st.session_state.form_answer_single = answer[0]

        elif q_type == QuestionType.MULTI.value:
            cur_multi = st.session_state.form_answer_multi
            answer = st.multiselect(
                "正确答案", ["A", "B", "C", "D"],
                default=cur_multi, key=f"ans_m_{fv}"
            )
            st.session_state.form_answer_multi = answer

        elif q_type == QuestionType.TRUE_FALSE.value:
            cur_tf = st.session_state.form_answer_tf
            tf_idx = 0 if cur_tf == "正确" else 1
            answer = [st.radio("正确答案", ["正确", "错误"], index=tf_idx, key=f"ans_tf_{fv}")]
            st.session_state.form_answer_tf = answer[0]

        else:  # 填空题
            answer = [st.text_input(
                "正确答案",
                value=st.session_state.form_answer_blank,
                key=f"ans_fb_{fv}"
            )]
            st.session_state.form_answer_blank = answer[0]

        # =========================
        # 操作按钮
        # =========================
        btn_col1, btn_col2 = st.columns(2)
        with btn_col1:
            save_clicked = st.button(
                "保存题目", type="primary",
                use_container_width=True
            )
        with btn_col2:
            cancel_clicked = False
            if edit_mode:
                cancel_clicked = st.button(
                    "取消编辑", use_container_width=True
                )

        if cancel_clicked:
            st.session_state.editing_question = None
            st.session_state.prev_editing_id = None
            st.session_state.form_version += 1
            st.session_state.form_q_type = QuestionType.SINGLE.value
            st.session_state.form_text = ""
            st.session_state.form_category = ""
            st.session_state.form_difficulty = "medium"
            st.session_state.form_points = 1
            st.session_state.form_explanation = ""
            st.session_state.form_options = ["", "", "", ""]
            st.session_state.form_answer_single = "A"
            st.session_state.form_answer_multi = []
            st.session_state.form_answer_tf = "正确"
            st.session_state.form_answer_blank = ""
            st.rerun()

        if save_clicked:
            data = {
                "type": q_type,
                "text": question_text,
                "options": options if q_type in choice_types else [],
                "answer": answer,
                "points": points,
                "category": category,
                "difficulty": difficulty,
                "explanation": explanation
            }

            if edit_mode:
                data["id"] = editing_q["id"]
                self.dm.update_question(editing_q["id"], data)
                st.success("更新成功")
            else:
                self.dm.add_question(data)
                st.success("添加成功")

            st.session_state.editing_question = None
            st.session_state.prev_editing_id = None
            st.session_state.form_version += 1
            st.session_state.form_q_type = QuestionType.SINGLE.value
            st.session_state.form_text = ""
            st.session_state.form_category = ""
            st.session_state.form_difficulty = "medium"
            st.session_state.form_points = 1
            st.session_state.form_explanation = ""
            st.session_state.form_options = ["", "", "", ""]
            st.session_state.form_answer_single = "A"
            st.session_state.form_answer_multi = []
            st.session_state.form_answer_tf = "正确"
            st.session_state.form_answer_blank = ""
            st.rerun()

    def _create_exam(self) -> None:
        """创建考试 - 显示已有考试列表及题目详情，支持创建新考试"""
        st.subheader("创建新考试")

        # =========================
        # 已有考试列表
        # =========================
        all_exams = self.dm.get_all_exams()
        all_questions = self.dm.get_all_questions()
        q_map = {q["id"]: q for q in all_questions}

        if all_exams:
            st.markdown(f"### 已有考试（共 {len(all_exams)} 场）")

            for exam in all_exams:
                status = "🟢 进行中" if exam.get("is_active", False) else "🔴 已停用"
                q_ids = exam.get("question_ids", [])
                total_pts = exam.get("total_points", 0)

                with st.expander(
                    f"**{exam.get('title', '未命名')}** "
                    f"| {exam.get('duration_minutes', 0)}分钟 "
                    f"| {total_pts}分 "
                    f"| {len(q_ids)}题 "
                    f"| {status}"
                ):
                    col1, col2 = st.columns([3, 1])

                    with col1:
                        st.write(f"**描述:** {exam.get('description', '无')}")
                        st.write(f"**及格线:** {exam.get('passing_score', 60)}%")
                        st.write(f"**创建时间:** {exam.get('created_at', '未知')[:19]}")

                        # 显示题目列表
                        st.markdown("**包含题目:**")
                        if q_ids:
                            for idx, qid in enumerate(q_ids):
                                q = q_map.get(qid)
                                if q:
                                    type_name = {
                                        QuestionType.SINGLE.value: "单选",
                                        QuestionType.MULTI.value: "多选",
                                        QuestionType.TRUE_FALSE.value: "判断",
                                        QuestionType.FILL_BLANK.value: "填空"
                                    }.get(q["type"], q["type"])
                                    st.write(
                                        f"  {idx + 1}. [{type_name}] "
                                        f"{q['text'][:40]}... "
                                        f"({q.get('points', 1)}分)"
                                    )
                                else:
                                    st.write(f"  {idx + 1}. ⚠️ 题目 {qid} 已不存在")
                        else:
                            st.warning("该考试未关联任何题目")

                    with col2:
                        # 启用/停用切换
                        new_status = not exam.get("is_active", False)
                        btn_label = "停用" if exam.get("is_active") else "启用"
                        if st.button(btn_label, key=f"toggle_exam_{exam['id']}"):
                            exam_data = dict(exam)
                            exam_data["is_active"] = new_status
                            self.dm.update_exam(exam["id"], exam_data)
                            st.success(f"已{btn_label}")
                            st.rerun()

                        if st.button("删除", key=f"del_exam_{exam['id']}", type="secondary"):
                            if self.dm.delete_exam(exam["id"]):
                                st.success("考试已删除")
                                st.rerun()

            st.divider()
        else:
            st.info("暂无已创建的考试")

        # =========================
        # 创建新考试表单
        # =========================
        st.markdown("### 新建考试")

        with st.form("create_exam_form"):
            title = st.text_input("考试标题")
            description = st.text_area("考试描述", height=80)
            duration = st.number_input("考试时长(分钟)", min_value=10, max_value=180, value=60)
            passing_score = st.number_input("及格分数线(%)", min_value=0, max_value=100, value=60)

            # 选择题目
            selected_ids = []

            if all_questions:
                st.write("选择题目:")

                # 按分类分组
                categories = {}
                for q in all_questions:
                    category = q.get("category", "未分类")
                    if category not in categories:
                        categories[category] = []
                    categories[category].append(q)

                for category, q_list in categories.items():
                    with st.expander(f"{category} ({len(q_list)}题)"):
                        for q in q_list:
                            type_name = {
                                QuestionType.SINGLE.value: "单选",
                                QuestionType.MULTI.value: "多选",
                                QuestionType.TRUE_FALSE.value: "判断",
                                QuestionType.FILL_BLANK.value: "填空"
                            }.get(q["type"], q["type"])
                            if st.checkbox(
                                f"[{type_name}] {q['text'][:40]}... ({q['points']}分)",
                                key=f"select_{q['id']}"
                            ):
                                selected_ids.append(q["id"])
            else:
                st.warning("请先添加题目到题库")

            if st.form_submit_button("创建考试", type="primary"):
                if not title:
                    st.error("请输入考试标题")
                elif not selected_ids:
                    st.error("请至少选择一道题目")
                else:
                    # 计算总分
                    total_points = sum(
                        q["points"] for q in all_questions if q["id"] in selected_ids
                    )

                    exam = {
                        "title": title,
                        "description": description,
                        "duration_minutes": duration,
                        "total_points": total_points,
                        "passing_score": passing_score,
                        "question_ids": selected_ids,
                        "is_active": True,
                        "created_at": datetime.now().isoformat()
                    }

                    if self.dm.add_exam(exam):
                        st.success("考试创建成功！")
                        st.rerun()
                    else:
                        st.error("创建失败，请重试")

    def _manage_scores(self) -> None:
        """成绩管理"""
        st.subheader("成绩管理")

        all_scores = self.dm.get_all_scores()

        if not all_scores:
            st.info("暂无成绩记录")
            return

        # 成绩统计
        total_exams = len(all_scores)
        passed_exams = sum(1 for score in all_scores if score.get("is_passed", False))
        avg_score = sum(score.get("score", 0) for score in all_scores) / total_exams if total_exams > 0 else 0

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("总考试次数", total_exams)
        with col2:
            st.metric("通过次数", passed_exams)
        with col3:
            st.metric("平均分", f"{avg_score:.1f}")

        # 成绩表格
        score_data = []
        for i, score in enumerate(all_scores):
            score_data.append({
                "序号": i + 1,
                "考试ID": score.get("exam_id", ""),
                "学生": score.get("username", ""),
                "分数": f"{score.get('score', 0):.1f}%",
                "得分/总分": f"{score.get('earned_points', 0)}/{score.get('total_points', 0)}",
                "是否通过": "✅" if score.get("is_passed", False) else "❌",
                "提交时间": score.get("submitted_at", "")[:19]
            })

        if score_data:
            df = pd.DataFrame(score_data)
            st.dataframe(df)

        # 详细查看
        st.subheader("详细成绩查看")
        if all_scores:
            score_options = [f"[{i}] {s['username']} - {s['exam_id']} ({s['score']}%)"
                             for i, s in enumerate(all_scores)]
            selected_score = st.selectbox("选择成绩记录", score_options)

            if selected_score:
                # 从选项中提取索引
                import re
                match = re.search(r'\[(\d+)]', selected_score)
                if match:
                    idx = int(match.group(1))
                    if idx < len(all_scores):
                        score = all_scores[idx]
                        st.write(f"**学生:** {score.get('username')}")
                        st.write(f"**考试:** {score.get('exam_id')}")
                        st.write(
                            f"**得分:** {score.get('score')}% ({score.get('earned_points')}/{score.get('total_points')}分)")
                        st.write(f"**是否通过:** {'✅ 通过' if score.get('is_passed') else '❌ 未通过'}")

                        # 显示详细答题情况
                        detailed_results = score.get("detailed_results", [])
                        if detailed_results:
                            st.subheader("答题详情")
                            for i, result in enumerate(detailed_results):
                                with st.expander(f"第{i + 1}题: {result.get('question_text', '')[:30]}..."):
                                    st.write(f"**你的答案:** {result.get('user_answer', '未作答')}")
                                    st.write(f"**正确答案:** {result.get('correct_answer', '')}")
                                    st.write(f"**得分:** {result.get('earned', 0)}/{result.get('points', 1)}")
                                    if result.get("explanation"):
                                        st.info(f"**解析:** {result['explanation']}")

    def _show_admin_dashboard(self) -> None:
        """管理员仪表板"""
        self.ui.display_header(f"👑 管理员面板")

        st.info("管理员功能开发中...")

    def _show_student_scores(self) -> None:
        """显示学生成绩"""
        st.subheader("我的成绩")

        if not st.session_state.user:
            return

        username = st.session_state.user["username"]
        scores = self.dm.get_user_scores(username)

        if not scores:
            st.info("暂无成绩记录")
            return

        # 计算统计信息
        total_exams = len(scores)
        passed_exams = sum(1 for score in scores if score.get("is_passed", False))
        avg_score = sum(score.get("score", 0) for score in scores) / total_exams if total_exams > 0 else 0

        # 显示统计信息
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("参加考试", total_exams)
        with col2:
            st.metric("通过考试", passed_exams)
        with col3:
            st.metric("平均分", f"{avg_score:.1f}%")

        # 显示成绩表格
        score_data = []
        for i, score in enumerate(scores):
            score_data.append({
                "序号": i + 1,
                "考试ID": score.get("exam_id", ""),
                "分数": f"{score.get('score', 0):.1f}%",
                "得分/总分": f"{score.get('earned_points', 0)}/{score.get('total_points', 0)}",
                "是否通过": "✅ 通过" if score.get("is_passed", False) else "❌ 未通过",
                "提交时间": score.get("submitted_at", "")[:19]
            })

        if score_data:
            df = pd.DataFrame(score_data)
            st.dataframe(df)

        # 详细查看
        st.subheader("考试详情")
        if scores:
            score_options = [f"[{i}] {s['exam_id']} - {s['score']}%" for i, s in enumerate(scores)]
            selected_score = st.selectbox("选择考试查看详情", score_options)

            if selected_score:
                # 从选项中提取索引
                import re
                match = re.search(r'\[(\d+)]', selected_score)
                if match:
                    idx = int(match.group(1))
                    if idx < len(scores):
                        self._show_exam_result(scores[idx])

    def _show_exam_result(self, score: Dict) -> None:
        """显示考试结果详情"""
        st.write(f"**考试:** {score.get('exam_id')}")
        st.write(f"**分数:** {score.get('score')}%")
        st.write(f"**得分:** {score.get('earned_points')}/{score.get('total_points')}")
        st.write(f"**状态:** {'✅ 通过' if score.get('is_passed') else '❌ 未通过'}")

        # 显示每道题的答题情况
        detailed_results = score.get("detailed_results", [])
        if detailed_results:
            st.subheader("答题详情")
            for i, result in enumerate(detailed_results):
                with st.container():
                    st.markdown(f"**第{i + 1}题:** {result.get('question_text', '')}")

                    col1, col2 = st.columns(2)
                    with col1:
                        st.write(f"**你的答案:** {result.get('user_answer', '未作答')}")
                    with col2:
                        st.write(f"**正确答案:** {result.get('correct_answer', '')}")

                    if result.get("is_correct"):
                        st.success(f"✅ 正确 ({result.get('earned', 0)}/{result.get('points', 1)}分)")
                    else:
                        st.error(f"❌ 错误 ({result.get('earned', 0)}/{result.get('points', 1)}分)")

                    if result.get("explanation"):
                        st.info(f"**解析:** {result['explanation']}")

                    st.divider()

    def _take_exam(self) -> None:
        """参加考试"""
        if not st.session_state.current_exam:
            st.error("没有选择考试")
            return

        exam = st.session_state.current_exam

        # 检查是否已提交
        if st.session_state.exam_submitted:
            self._show_exam_submission()
            return

        # 显示考试信息
        col1, col2, col3 = st.columns(3)
        with col1:
            st.subheader(exam["title"])
        with col2:
            st.write(f"时长: {exam['duration_minutes']}分钟")
        with col3:
            if st.session_state.exam_start_time:
                elapsed = (datetime.now() - st.session_state.exam_start_time).total_seconds()
                remaining = exam['duration_minutes'] * 60 - elapsed
                minutes = int(remaining // 60)
                seconds = int(remaining % 60)
                st.write(f"剩余时间: {minutes:02d}:{seconds:02d}")

                if remaining <= 0:
                    st.error("考试时间已到！")
                    self._submit_exam()
                    return

        st.write(exam.get("description", ""))
        st.divider()

        # 生成试卷
        questions, total_points = self.engine.generate_paper(exam)

        # 显示题目
        answers = {}
        for i, question in enumerate(questions):
            answer = self.ui.display_question(question, i)
            if answer is not None:
                answers[str(i)] = answer

        # 保存答案
        st.session_state.exam_answers = answers

        # 提交按钮
        col1, col2, col3 = st.columns([2, 1, 1])
        with col2:
            if st.button("保存进度", use_container_width=True):
                st.success("答案已保存")
        with col3:
            if st.button("提交试卷", type="primary", use_container_width=True):
                self._submit_exam()

    def _submit_exam(self) -> None:
        """提交考试"""
        if not st.session_state.current_exam or not st.session_state.user:
            return

        exam = st.session_state.current_exam
        questions, _ = self.engine.generate_paper(exam)

        # 评分
        result = self.engine.grade_answers(
            questions,
            st.session_state.exam_answers,
            st.session_state.user["username"],
            exam["id"]
        )

        st.session_state.exam_submitted = True
        st.session_state.exam_result = result
        st.rerun()

    def _show_exam_submission(self) -> None:
        """显示考试提交结果"""
        if not st.session_state.exam_result:
            return

        result = st.session_state.exam_result

        # 显示结果
        st.subheader("考试结果")

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("得分", f"{result['score_percent']}%")
        with col2:
            st.metric("得分/总分", f"{result['earned_points']}/{result['total_points']}")
        with col3:
            status = "✅ 通过" if result["is_passed"] else "❌ 未通过"
            st.metric("状态", status)

        # 显示详细结果
        st.subheader("答题详情")
        detailed_results = result.get("detailed_results", [])

        for i, detail in enumerate(detailed_results):
            with st.container():
                st.markdown(f"**第{i + 1}题:** {detail.get('question_text', '')}")

                col1, col2 = st.columns(2)
                with col1:
                    st.write(f"**你的答案:** {detail.get('user_answer', '未作答')}")
                with col2:
                    st.write(f"**正确答案:** {detail.get('correct_answer', '')}")

                if detail.get("is_correct"):
                    st.success(f"✅ 正确 ({detail.get('earned', 0)}/{detail.get('points', 1)}分)")
                else:
                    st.error(f"❌ 错误 ({detail.get('earned', 0)}/{detail.get('points', 1)}分)")

                if detail.get("explanation"):
                    st.info(f"**解析:** {detail['explanation']}")

                st.divider()

        # 返回按钮
        if st.button("返回首页", type="primary"):
            st.session_state.current_exam = None
            st.session_state.exam_submitted = False
            st.session_state.exam_result = None
            st.rerun()


def main():
    """主函数"""
    st.set_page_config(
        page_title="Stewie陈的在线考试系统",
        page_icon="📚",
        layout="wide"
    )

    # 隐藏Streamlit默认样式
    hide_st_style = """
    <style>
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    </style>
    """
    st.markdown(hide_st_style, unsafe_allow_html=True)

    # 运行应用
    app = ExamSystem()

    # 检查是否正在考试
    if st.session_state.current_exam:
        app._take_exam()
    else:
        app.run()

if __name__ == "__main__":
    main()