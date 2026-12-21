"""应用工厂。

分域 Blueprint，全部挂在 /api/v1 下。蓝图注册顺序不影响路由查找，
但会影响 url_map 的导出顺序，因此这里按"公开 → 需鉴权"排列，便于人工核对。
"""

from __future__ import annotations

import logging

from flask import Flask, jsonify

from app.config import Settings
from app.contract import init_contract
from app.models import db

API_PREFIX = "/api/v1"


def create_app(overrides: dict | None = None) -> Flask:
    settings = Settings(overrides)

    app = Flask(__name__, static_folder=None, static_url_path="")
    app.config.update(
        SECRET_KEY=settings.jwt_secret,
        # 留 1MB 编码余量：multipart 边界与表单字段会占用少量额外字节，
        # 精确的 20MB 校验由上传视图按 file_size 执行（见 app/documents.py）
        MAX_CONTENT_LENGTH=settings.max_upload_bytes + 1024 * 1024,
        SQLALCHEMY_DATABASE_URI=settings.database_url,
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        PROPAGATE_EXCEPTIONS=False,
    )
    # 中文不转义，键序保持插入顺序（外壳字段按契约固定顺序输出）
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    app.extensions["settings"] = settings
    # 每个 app 实例独立一份 BM25 索引（测试隔离；生产单进程共用一个）
    from app.indexing import EXTENSION_KEY, Bm25Index

    app.extensions[EXTENSION_KEY] = Bm25Index()

    _configure_logging(app, settings)
    settings.ensure_dirs()

    db.init_app(app)
    init_contract(app)

    # ---- 蓝图 ----
    from app import analytics as analytics_mod
    from app import admin as admin_mod
    from app import auth as auth_mod
    from app import calendar as calendar_mod
    from app import favorites as favorites_mod
    from app import feedback as feedback_mod
    from app import documents as documents_mod
    from app import guides as guides_mod
    from app import health as health_mod
    from app import matching as matching_mod
    from app import plans as plans_mod
    from app import policy_updates as policy_updates_mod
    from app import qa as qa_mod
    from app import recommend as recommend_mod
    from app import rules as rules_mod
    from app import student_profile as student_profile_mod
    from app import student_record as student_record_mod
    from app import tasks as tasks_mod
    from app import workflows as workflows_mod

    app.register_blueprint(health_mod.bp, url_prefix=API_PREFIX)
    app.register_blueprint(auth_mod.bp, url_prefix=API_PREFIX)
    app.register_blueprint(student_profile_mod.bp, url_prefix=API_PREFIX)
    app.register_blueprint(student_record_mod.bp, url_prefix=API_PREFIX)
    app.register_blueprint(admin_mod.bp, url_prefix=API_PREFIX)
    app.register_blueprint(documents_mod.bp, url_prefix=API_PREFIX)
    # 校园事务指南（R12）只读：正文实时取自 documents / document_chunks，
    # 没有自己的表，因此不需要迁移，也不会与知识库产生第二份真值
    app.register_blueprint(guides_mod.bp, url_prefix=API_PREFIX)
    app.register_blueprint(qa_mod.bp, url_prefix=API_PREFIX)
    app.register_blueprint(rules_mod.bp, url_prefix=API_PREFIX)
    app.register_blueprint(matching_mod.bp, url_prefix=API_PREFIX)
    # 政策推荐（R13）同样只读：画像取 match_sessions、条件取已复核规则、
    # 原文取 document_chunks，推荐本身是纯函数，没有自己的表也不需要迁移
    app.register_blueprint(recommend_mod.bp, url_prefix=API_PREFIX)
    app.register_blueprint(plans_mod.bp, url_prefix=API_PREFIX)
    # 政策更新提醒（R15）：只读。版本关系仍在 documents 上（supersedes_id），
    # 这里只是把"最近变了什么"按学生视角聚合出来
    app.register_blueprint(policy_updates_mod.bp, url_prefix=API_PREFIX)
    app.register_blueprint(tasks_mod.bp, url_prefix=API_PREFIX)
    # 办事评价与纠错反馈（R16）：答案评价仍走 qa.py 的既有接口，这里只挂
    # 纠错反馈的写入口 + 管理员反馈管理 + 统计；反馈不写正式政策内容
    app.register_blueprint(feedback_mod.bp, url_prefix=API_PREFIX)
    # 常用政策收藏（R17）：一张 user+target 关联表，四类目标（政策/指南/问答/计划）
    # 实时 JOIN 展示，不改动任何既有表；收藏数据按当前账号隔离
    app.register_blueprint(favorites_mod.bp, url_prefix=API_PREFIX)

    # 校园日历（R14）：任务与个人日程在接口层合并成一种形状。
    # 个人日程需要一张表（tasks.plan_id 是 NOT NULL，且 create_all 不改老库），
    # 任务侧零新表、零新列，改期与完成都走既有的 /tasks 接口
    app.register_blueprint(calendar_mod.bp, url_prefix=API_PREFIX)
    app.register_blueprint(workflows_mod.bp, url_prefix=API_PREFIX)
    # 管理看板独立一个蓝图：它是只读聚合，与 workflows 的写入路径没有关系
    app.register_blueprint(analytics_mod.bp, url_prefix=API_PREFIX)

    _register_root_route(app)

    for warning in settings.secret_warnings:
        app.logger.warning(warning)

    return app


def _register_root_route(app: Flask) -> None:
    """根路径：有前端构建产物就托管它，没有就回一句人类可读的 JSON 说明。

    **为什么打包版必须托管前端**：交付给别人的是一份 exe，不可能让人再装 node 跑 `vite dev`。
    前端用 history 路由（/plans 这类地址），所以非资源路径要回落到 index.html；
    但 `/api/*` 的 404 必须仍然是 JSON——把 HTML 当 JSON 返回，前端会报"解析失败"，
    真正的原因（接口不存在）反而被掩盖。
    """
    from flask import abort, send_from_directory

    from app import paths

    dist = paths.frontend_dist()

    if dist is None:

        @app.get("/")
        def root_json():
            return jsonify({
                "name": "知校 · 校园政策智能理解与事务规划系统",
                "api": API_PREFIX,
                "health": f"{API_PREFIX}/health",
                "hint": "前端未构建：cd frontend && npm run build 后重启，根路径会自动托管页面",
                "docs": "https://github.com/liqing-258/campus-policy-planner",
            })

        return

    @app.get("/")
    def root_index():
        return send_from_directory(dist, "index.html")

    @app.get("/<path:filename>")
    def static_or_spa(filename: str):
        if filename.startswith("api/"):
            abort(404)
        if (dist / filename).is_file():
            return send_from_directory(dist, filename)
        return send_from_directory(dist, "index.html")


def _configure_logging(app: Flask, settings: Settings) -> None:
    level = getattr(logging, settings.log_level, logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )
    app.logger.setLevel(level)


def dump_routes(app: Flask) -> list[dict]:
    """导出真实路由表，供文档数字复核（禁止手填接口数）。"""
    rows = []
    for rule in app.url_map.iter_rules():
        if rule.endpoint == "static":
            continue
        methods = sorted(rule.methods - {"HEAD", "OPTIONS"})
        for method in methods:
            rows.append({
                "method": method,
                "rule": str(rule),
                "endpoint": rule.endpoint,
            })
    return sorted(rows, key=lambda r: (r["rule"], r["method"]))
