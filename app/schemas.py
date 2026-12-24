"""请求契约（pydantic v2）。

为什么单独一个文件：契约规范要求"请求体 extra='forbid'，未知字段直接 1001"。
把校验集中在这里，路由函数只接受已校验的数据，避免各处手写 if 判断。
"""

from __future__ import annotations

from datetime import date

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from app.errors import InvalidParam


class StrictModel(BaseModel):
    """统一开启未知字段拒绝。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LoginRequest(StrictModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=72)


class RegisterRequest(StrictModel):
    """学生自助注册。

    字段与界面上那几栏一一对应：**学生姓名 / 学号 / 数字验证码**，外加一个可选密码。
    为什么密码可选：需求只提了三栏，但登录必须有密码，所以留空时用「学号后 6 位」
    作初始口令，并在响应里明确告诉调用方用了哪条规则——悄悄给用户一个他自己
    不知道的密码，比让他多填一栏更糟。
    """

    display_name: str = Field(min_length=2, max_length=20)
    student_no: str = Field(min_length=4, max_length=20, pattern=r"^[0-9A-Za-z]+$")
    password: str | None = Field(default=None, max_length=72)
    captcha_id: str = Field(min_length=8, max_length=64)
    captcha_code: str = Field(min_length=4, max_length=4, pattern=r"^\d{4}$")

    @field_validator("display_name")
    @classmethod
    def _name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("姓名不能为空")
        return value

    @field_validator("password")
    @classmethod
    def _password_strength(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        if len(value) < 6:
            raise ValueError("密码至少 6 位")
        return value


# ---------- R24-E：个人资料与管理员管理（Q4 新增范围） ----------
class AccountUpdateRequest(StrictModel):
    display_name: str = Field(min_length=2, max_length=64)

    @field_validator("display_name")
    @classmethod
    def _account_name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("姓名不能为空")
        return value


class ChangePasswordRequest(StrictModel):
    current_password: str = Field(min_length=1, max_length=72)
    new_password: str = Field(min_length=6, max_length=72)


class AdminUserCreateRequest(StrictModel):
    username: str = Field(min_length=4, max_length=64, pattern=r"^[0-9A-Za-z_.-]+$")
    display_name: str = Field(min_length=2, max_length=64)
    role: str
    password: str = Field(min_length=6, max_length=72)

    @field_validator("role")
    @classmethod
    def _role(cls, value: str):
        from shared.enums import ROLES
        return _check_in(value, ROLES, "角色")


class AdminUserUpdateRequest(StrictModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=64)
    role: str | None = None
    new_password: str | None = Field(default=None, min_length=6, max_length=72)

    @field_validator("role")
    @classmethod
    def _role(cls, value: str | None):
        if value is None:
            return value
        from shared.enums import ROLES
        return _check_in(value, ROLES, "角色")


class DocumentContentReviewRequest(StrictModel):
    status: str
    note: str | None = Field(default=None, max_length=500)

    @field_validator("status")
    @classmethod
    def _review_status(cls, value: str):
        allowed = ("pending", "needs_changes", "reviewed")
        if value not in allowed:
            raise ValueError("内容核对状态只能是 pending / needs_changes / reviewed")
        return value


def validate(schema: type[StrictModel], payload: dict) -> BaseModel:
    """统一把 pydantic 的 ValidationError 翻译成 1001，并给出可读字段名。"""
    try:
        return schema.model_validate(payload)
    except ValidationError as exc:
        first = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(x) for x in first.get("loc", ())) or "请求体"
        reason = first.get("msg", "格式不正确")
        if first.get("type") == "extra_forbidden":
            reason = "不允许的字段"
        raise InvalidParam(f"参数校验失败：{loc} {reason}")


# ---------- 文档元数据字段 ----------
EFFECTIVE_STATUS_VALUES = ("active", "superseded", "expired", "unknown")
DOCUMENT_TEXT_FIELDS = {
    "title": 200,
    "department": 100,
    "academic_year": 16,
    "version_label": 32,
    "scope_note": 200,
}


def optional_text(raw: str | None, field: str) -> str | None:
    """上传表单里的可选文本字段：空串归一为 None，超长直接 1001。"""
    if raw is None:
        return None
    value = raw.strip()
    if value == "":
        return None
    limit = DOCUMENT_TEXT_FIELDS.get(field)
    if limit and len(value) > limit:
        raise InvalidParam(f"{field} 长度不能超过 {limit} 个字符")
    return value


def effective_status(raw: str | None) -> str:
    if raw is None or raw.strip() == "":
        return "unknown"
    value = raw.strip()
    if value not in EFFECTIVE_STATUS_VALUES:
        raise InvalidParam(
            "effective_status 必须是 " + "/".join(EFFECTIVE_STATUS_VALUES) + " 之一"
        )
    return value


def optional_date(raw: str | None, field: str = "published_at") -> date | None:
    if raw is None or raw.strip() == "":
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        raise InvalidParam(f"{field} 必须是 YYYY-MM-DD 格式")


# ---------- M4：检索与问答 ----------
class SearchRequest(StrictModel):
    """纯检索（调试/演示）。"""

    query: str = Field(min_length=1, max_length=300)
    top_k: int = Field(default=6, ge=1, le=20)
    document_ids: list[str] | None = None
    # 显式传 0 可临时关掉拒答闸门，仅用于调试对照——正常问答不传
    min_coverage: float | None = Field(default=None, ge=0.0, le=1.0)


class AskRequest(StrictModel):
    """提问。conversation_id 为空则新建会话；带 scope_document_ids 可限定只在这些文件里找。

    `use_history`（M6 新增，默认开）：带 conversation_id 时把最近几轮问答拼进 Prompt，
    用于理解"那成绩单呢"这类指代。关掉它的唯一理由是测试与评测——
    评测集里每条问题都是独立的，带上历史会污染结果。
    """

    question: str = Field(min_length=1, max_length=500)
    conversation_id: str | None = Field(default=None, max_length=26)
    top_k: int = Field(default=6, ge=1, le=20)
    scope_document_ids: list[str] | None = None
    use_history: bool = True


class LlmAnswer(StrictModel):
    """**模型输出的契约**（N-01 契约校验闸就守在这里）。

    为什么用 pydantic 而不是手写 if：
    - 模型返回 `cited: "1,2"`（字符串）、`confidence: "HIGH"`（大写）、多给一个 `explanation` 字段，
      都属于常态。手写 if 只能挡住想得到的几种，pydantic 一次挡住全部形状问题。
    - `extra="forbid"` 是故意的：模型自作主张加字段时，宁可让它重试一次，
      也不要带着不确定字段往下走——下游引用校验依赖字段名精确。

    字段含义：
    - `answer`：给用户看的答案正文。**证据不足时应为空串**，并让 sufficient=false。
    - `cited`：引用的片段编号（1-based），必须是候选列表里真实存在的编号。
    - `sufficient`：模型自评证据是否足够。这是第二道拒答闸（第一道是覆盖率）。
    - `confidence`：提示性字段，不参与判定，只用于前端着色。
    """

    answer: str = Field(default="", max_length=4000)
    cited: list[int] = Field(default_factory=list, max_length=20)
    sufficient: bool = True
    confidence: str = Field(default="medium")

    @field_validator("confidence", mode="before")
    @classmethod
    def _normalize_confidence(cls, value):
        """大小写与非法值都归一，不让它把整条回答废掉——它只是提示字段。"""
        if not isinstance(value, str):
            return "medium"
        lowered = value.strip().lower()
        return lowered if lowered in ("high", "medium", "low") else "medium"

    @field_validator("cited", mode="before")
    @classmethod
    def _drop_booleans(cls, value):
        """`cited: [true]` 会被 pydantic 宽松模式转成 `[1]`，从而**误指到片段 1**。

        这类"看起来合法的错误引用"比明显的越界更危险：它通得过类型校验，
        用户却会看到一条根本不对应问题的出处。因此在进入校验前先滤掉布尔值。
        """
        if isinstance(value, list):
            return [v for v in value if not isinstance(v, bool)]
        return value


# ============================================================ M5：规则 / 匹配 / 计划 / 任务
def _check_in(value: str | None, allowed: tuple[str, ...], label: str) -> str | None:
    """把"取值不在白名单"翻译成 1001，而不是让 pydantic 报一个用户看不懂的类型错误。

    用校验器而不是 Literal：白名单是 shared/enums.py 里的一份定义，
    用 Literal 就得在这里再抄一遍——两份清单早晚会不一致。
    """
    if value is None:
        return value
    if value not in allowed:
        raise ValueError(f"{label}必须是 {'/'.join(allowed)} 之一")
    return value


class ExtractRequest(StrictModel):
    """规则抽取入参。不传 chunk_ids 表示整篇抽取。"""

    chunk_ids: list[str] | None = Field(default=None, max_length=200)
    max_rules_per_chunk: int = Field(default=8, ge=1, le=20)


class ExtractedRule(StrictModel):
    """模型输出的一条规则。**字段类型全部宽松**，逐条合法性由服务层判定。

    为什么不在这里用 Literal 卡死 operator：一条规则算子写错，应该丢掉这一条并告诉
    用户"第 3 条算子不认识"，而不是让整次抽取因为一条脏数据全盘失败。
    """

    chunk_index: int
    rule_code: str = Field(min_length=1, max_length=32)
    rule_type: str = Field(min_length=1, max_length=24)
    description: str = Field(min_length=1, max_length=500)
    field_key: str | None = Field(default=None, max_length=64)
    operator: str | None = Field(default=None, max_length=20)
    expected_value: str | None = Field(default=None, max_length=200)
    target_group: str | None = Field(default=None, max_length=64)
    required_information: str | None = Field(default=None, max_length=500)
    effective_period: str | None = Field(default=None, max_length=64)
    page_or_section: str | None = Field(default=None, max_length=100)
    original_quote: str = Field(min_length=1, max_length=1000)
    confidence: str | None = Field(default=None, max_length=12)


class RuleExtractionPayload(StrictModel):
    rules: list[ExtractedRule] = Field(default_factory=list)


class RulePatch(StrictModel):
    """管理员修正规则。全部可选，至少给一个字段。"""

    rule_type: str | None = None
    description: str | None = Field(default=None, max_length=500)
    field_key: str | None = None
    operator: str | None = None
    expected_value: str | None = Field(default=None, max_length=200)
    target_group: str | None = Field(default=None, max_length=64)
    required_information: str | None = Field(default=None, max_length=500)
    effective_period: str | None = Field(default=None, max_length=64)
    review_status: str | None = None

    @field_validator("rule_type")
    @classmethod
    def _rule_type(cls, value):
        from shared.enums import RULE_TYPES
        return _check_in(value, RULE_TYPES, "规则类型")

    @field_validator("operator")
    @classmethod
    def _operator(cls, value):
        from shared.enums import RULE_OPERATORS
        return _check_in(value, RULE_OPERATORS, "算子")

    @field_validator("field_key")
    @classmethod
    def _field_key(cls, value):
        from shared.enums import RULE_FIELD_KEYS
        return _check_in(value, RULE_FIELD_KEYS, "画像字段")

    @field_validator("review_status")
    @classmethod
    def _review_status(cls, value):
        from shared.enums import REVIEW_STATUSES
        return _check_in(value, REVIEW_STATUSES, "复核状态")


class RuleApplicabilityRequest(StrictModel):
    """管理员判定「这份政策是否参与资格匹配」（R20）。

    `note` 在标记「不适用」时**必填**（服务层校验，不放这里）：它是给下一个看
    这份文件的人看的依据，不是给机器读的枚举。理由空着，半年后没人知道
    当初为什么判定食堂指南不参与资格匹配。
    """

    applicability: str
    note: str | None = Field(default=None, max_length=500)

    @field_validator("applicability")
    @classmethod
    def _applicability(cls, value):
        from shared.enums import APPLICABILITIES
        return _check_in(value, APPLICABILITIES, "适用性标记")


class Profile(StrictModel):
    """学生画像。**字段全部可选**：缺字段是正常情况（对应 unknown/missing_info），

    不是错误——逼用户填齐所有字段才给匹配，等于把"信息不足"这个真实场景藏起来。
    白名单外字段一律 1001：见 shared/enums.py 里 PROFILE_FIELDS 的注释。
    """

    student_type: str | None = Field(default=None, max_length=64)
    grade: int | None = Field(default=None, ge=1, le=8)
    gpa: float | None = Field(default=None, ge=0, le=5)
    rank_percent: float | None = Field(default=None, ge=0, le=100)
    disciplinary_record: str | None = Field(default=None, max_length=64)
    poverty_certified: str | None = Field(default=None, max_length=16)
    major: str | None = Field(default=None, max_length=128)
    credits_earned: int | None = Field(default=None, ge=0, le=500)
    enrollment_status: str | None = Field(default=None, max_length=32)
    # R43：政治面貌、是否有挂科、条件式挂科门数（无=0，有=1–50）
    political_status: str | None = Field(default=None, max_length=16)
    has_failed_courses: str | None = Field(default=None, max_length=8)
    failed_course_count: int | None = Field(default=None, ge=0, le=50)

    @field_validator("political_status")
    @classmethod
    def _profile_political_status(cls, value: str | None) -> str | None:
        if value in (None, ""):
            return None
        from shared.enums import PROFILE_POLITICAL_STATUSES
        if value not in PROFILE_POLITICAL_STATUSES:
            raise ValueError("政治面貌只能是：中共党员、中共预备党员、共青团员、群众")
        return value

    @field_validator("has_failed_courses")
    @classmethod
    def _profile_failed_choice(cls, value: str | None) -> str | None:
        if value in (None, ""):
            return None
        from shared.enums import PROFILE_FAILED_CHOICES
        if value not in PROFILE_FAILED_CHOICES:
            raise ValueError("是否有挂科只能是：无（no）、有（yes）")
        return value

    @model_validator(mode="after")
    def _profile_cross_field_rules(self):
        from shared.enums import GRADE_MAX_BY_STUDENT_TYPE
        limit = GRADE_MAX_BY_STUDENT_TYPE.get(self.student_type or "")
        if limit is not None and self.grade is not None and self.grade > limit:
            raise ValueError(f"{self.student_type}的年级只能是 1–{limit}")
        if self.has_failed_courses == "no":
            if self.failed_course_count not in (None, 0):
                raise ValueError("无挂科时挂科门数应为0")
            self.failed_course_count = 0
        elif self.has_failed_courses == "yes":
            if self.failed_course_count is None or not 1 <= self.failed_course_count <= 50:
                raise ValueError("有挂科时请填写挂科门数（1–50的整数）")
        else:
            # 未选择是否有挂科：门数不适用，0归一为未填写，非零/门数单独提交拒绝
            if self.failed_course_count not in (None, 0):
                raise ValueError("请先选择是否有挂科，再填写挂科门数")
            self.failed_course_count = None
        return self


class StudentRecordInput(StrictModel):
    """学生在校基本资料（R31）。

    与 `Profile`（资格匹配画像）分开：这里保存姓名/学号/籍贯等学籍资料，
    不参与匹配。整张表单项全部可选（未填写是正常的），但全空保存会被路由拒绝；
    空串归一为 None，确保清空某个输入框能真正清除旧值。
    """

    full_name: str | None = Field(default=None, max_length=64)
    student_no: str | None = Field(default=None, max_length=32)
    gender: str | None = Field(default=None, max_length=8)
    grade: str | None = Field(default=None, max_length=16)
    enrollment_year: int | None = Field(default=None, ge=1900, le=2100)
    college: str | None = Field(default=None, max_length=128)
    major: str | None = Field(default=None, max_length=128)
    class_name: str | None = Field(default=None, max_length=64)
    hometown: str | None = Field(default=None, max_length=128)
    political_status: str | None = Field(default=None, max_length=16)
    birth_date: date | None = None

    @field_validator("gender")
    @classmethod
    def _gender(cls, value: str | None) -> str | None:
        if value in (None, ""):
            return None
        if value not in ("男", "女", "其他"):
            raise ValueError("性别只能是：男、女、其他")
        return value

    @field_validator("political_status")
    @classmethod
    def _political_status(cls, value: str | None) -> str | None:
        if value in (None, ""):
            return None
        if value not in ("群众", "共青团员", "中共党员"):
            raise ValueError("身份只能是：群众、共青团员、中共党员")
        return value

    @field_validator("birth_date")
    @classmethod
    def _birth_date(cls, value: date | None) -> date | None:
        if value is not None and (value > date.today() or value < date(1900, 1, 1)):
            raise ValueError("出生日期必须晚于1900-01-01且不能晚于今天")
        return value

    @model_validator(mode="after")
    def _blank_text_to_none(self):
        for key in (
            "full_name", "student_no", "gender", "grade", "college", "major",
            "class_name", "hometown", "political_status",
        ):
            if getattr(self, key) == "":
                setattr(self, key, None)
        return self


class MatchRequest(StrictModel):
    """匹配入参。

    `target_group`（M6 新增）解决 M5 登记的缺口：同一份文件里可能同时写着
    励志奖学金（gpa≥3.0）与优秀学生奖学金（gpa≥3.5）两套条件，而匹配接口
    不按奖项过滤，于是 gpa 3.2 的励志申请人会被优秀奖学金那条判成"不符合"。
    传了 target_group 就只比对"未标注奖项"或"标注为同一奖项"的规则。
    """

    document_id: str = Field(min_length=1, max_length=26)
    profile: Profile = Field(default_factory=Profile)
    target_group: str | None = Field(default=None, max_length=64)


class FeedbackRequest(StrictModel):
    """答案反馈。

    `helpful=false` 时 `reason_code` **必填**：一条只有"👎"的反馈无法用来改进任何东西，
    而多了个下拉框的成本只有一次点击。这是产品判断，不是校验洁癖。
    """

    helpful: bool
    reason_code: str | None = Field(default=None, max_length=20)
    comment: str | None = Field(default=None, max_length=500)

    @field_validator("reason_code")
    @classmethod
    def _reason(cls, value):
        from shared.enums import FEEDBACK_REASONS

        return _check_in(value, FEEDBACK_REASONS, "原因码")

    @model_validator(mode="after")
    def _require_reason_when_unhelpful(self):
        if not self.helpful and not self.reason_code:
            raise ValueError("标记为「没有帮助」时必须给 reason_code")
        return self


class PlanDraftRequest(StrictModel):
    document_id: str = Field(min_length=1, max_length=26)
    match_session_id: str | None = Field(default=None, max_length=26)


class DraftTaskInput(StrictModel):
    """确认计划时前端回传的任务。临时 ID 只在本次请求内有效。

    `source_rule_code` / `due_source` / `note` / `needs_human_confirmation` 是草稿
    自带的溯源元数据，原样回存。它们只影响"这条任务从哪来、为什么缺日期"的展示，
    不参与任何资格判定——改它们不会让不符合条件的人通过匹配。
    """

    temp_id: str = Field(min_length=1, max_length=8)
    title: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    priority: str = "P2"
    due_at: str | None = None
    required_materials: str | None = Field(default=None, max_length=1000)
    dependency_ids: list[str] = Field(default_factory=list, max_length=50)
    source_rule_code: str | None = Field(default=None, max_length=32)
    due_source: str | None = Field(default=None, max_length=12)
    note: str | None = Field(default=None, max_length=500)
    needs_human_confirmation: bool = False

    @field_validator("priority")
    @classmethod
    def _priority(cls, value):
        from shared.enums import PRIORITIES
        return _check_in(value, PRIORITIES, "优先级")

    @field_validator("due_source")
    @classmethod
    def _due_source(cls, value):
        return _check_in(value, ("rule", "manual"), "日期来源")


class PlanConfirmRequest(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    tasks: list[DraftTaskInput] = Field(default_factory=list, max_length=50)


class PlanPatchRequest(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    status: str | None = None

    @field_validator("status")
    @classmethod
    def _status(cls, value):
        from shared.enums import PLAN_STATUSES
        return _check_in(value, PLAN_STATUSES, "计划状态")


class TaskCreateRequest(StrictModel):
    # R37：plan_id 可空——为空时是“计划与任务”页新建的独立个人任务/日程；
    # 带 plan_id 的旧路径（已确认政策计划下手工加待办）保持不变。
    plan_id: str | None = Field(default=None, min_length=1, max_length=26)
    title: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    priority: str = "P2"
    start_at: str | None = Field(default=None, max_length=64)
    due_at: str | None = None
    required_materials: str | None = Field(default=None, max_length=1000)

    @field_validator("priority")
    @classmethod
    def _priority(cls, value):
        from shared.enums import PRIORITIES
        return _check_in(value, PRIORITIES, "优先级")


class TaskPatchRequest(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    priority: str | None = None
    # R38：缺失起止时间的任务可在“设置时间”弹窗中补 start_at（与 due_at 同规则）。
    start_at: str | None = Field(default=None, max_length=64)
    due_at: str | None = None
    required_materials: str | None = Field(default=None, max_length=1000)

    @field_validator("priority")
    @classmethod
    def _priority(cls, value):
        from shared.enums import PRIORITIES
        return _check_in(value, PRIORITIES, "优先级")


class TaskStatusRequest(StrictModel):
    status: str

    @field_validator("status")
    @classmethod
    def _status(cls, value):
        from shared.enums import TASK_STATUSES
        return _check_in(value, TASK_STATUSES, "任务状态")


# ---------------------------------------------------------------- R14：校园日历
class CalendarEventCreateRequest(StrictModel):
    """学生手动添加的日程。

    `date` 只收 `YYYY-MM-DD`：日程是"哪一天"，不是"哪个时刻"。
    收 ISO 时间会逼着调用方编一个时区，而日历的格子只认日期。
    """

    title: str = Field(min_length=1, max_length=100)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    note: str | None = Field(default=None, max_length=500)
    category: str = "personal"

    @field_validator("category")
    @classmethod
    def _category(cls, value):
        from shared.enums import CALENDAR_CATEGORIES
        return _check_in(value, CALENDAR_CATEGORIES, "日程类型")

    @field_validator("date")
    @classmethod
    def _date_valid(cls, value: str) -> str:
        try:
            date.fromisoformat(value)
        except ValueError:
            raise ValueError("date 不是合法日期（应为 YYYY-MM-DD）")
        return value


class CalendarEventPatchRequest(StrictModel):
    """改日程。字段全部可选；`time` 传空串表示"取消具体时间"。"""

    title: str | None = Field(default=None, min_length=1, max_length=100)
    date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    # 空串是合法的：它表示"取消具体时间"，与"没传这个字段（不动）"是两件事
    time: str | None = Field(default=None, pattern=r"^$|^([01]\d|2[0-3]):[0-5]\d$")
    note: str | None = Field(default=None, max_length=500)
    category: str | None = None

    @field_validator("category")
    @classmethod
    def _category(cls, value):
        from shared.enums import CALENDAR_CATEGORIES
        return _check_in(value, CALENDAR_CATEGORIES, "日程类型")

    @field_validator("date")
    @classmethod
    def _date_valid(cls, value):
        if value is None:
            return value
        try:
            date.fromisoformat(value)
        except ValueError:
            raise ValueError("date 不是合法日期（应为 YYYY-MM-DD）")
        return value


# ---------------------------------------------------------------- R16：纠错反馈与反馈管理
class CorrectionFeedbackRequest(StrictModel):
    """对政策文件 / 指南 / 匹配结果的纠错反馈。

    `comment` 必填：纠错不同于"有用/没用"的一键评价，不写清楚"哪里错、错成什么样"，
    管理员无从核对。`reason_code` 可空（复用 FEEDBACK_REASONS，但纠错场景下并非
    每条都能归进那六类，不强制）。
    """

    target_type: str
    target_id: str = Field(min_length=1, max_length=64)
    document_id: str | None = Field(default=None, max_length=26)
    reason_code: str | None = Field(default=None, max_length=20)
    comment: str = Field(min_length=1, max_length=1000)

    @field_validator("target_type")
    @classmethod
    def _target_type(cls, value):
        from shared.enums import CORRECTION_TARGETS
        return _check_in(value, CORRECTION_TARGETS, "纠错对象类型")

    @field_validator("reason_code")
    @classmethod
    def _reason(cls, value):
        from shared.enums import FEEDBACK_REASONS
        return _check_in(value, FEEDBACK_REASONS, "原因码")


class FeedbackAdminUpdateRequest(StrictModel):
    """管理员更新反馈：改处理状态 + 写处理说明。字段全部可选，但至少要传一个。"""

    status: str | None = None
    admin_note: str | None = Field(default=None, max_length=2000)

    @field_validator("status")
    @classmethod
    def _status(cls, value):
        from shared.enums import FEEDBACK_STATUSES
        return _check_in(value, FEEDBACK_STATUSES, "处理状态")

    @model_validator(mode="after")
    def _require_something(self):
        if self.status is None and self.admin_note is None:
            raise ValueError("status 与 admin_note 至少传一个")
        return self


# ---------------------------------------------------------------- R17：常用政策收藏
class FavoriteCreateRequest(StrictModel):
    """收藏入参。只收 target_type + target_id——名称快照与关联政策由后端解析，
    前端不传 title，避免「前端随手传一个名称」与后端真值不一致。"""

    target_type: str
    target_id: str = Field(min_length=1, max_length=64)

    @field_validator("target_type")
    @classmethod
    def _target_type(cls, value):
        from shared.enums import FAVORITE_TARGETS
        return _check_in(value, FAVORITE_TARGETS, "收藏对象类型")
