# 资源集 - Resource Set Manager v2
# FastAPI + SQLite backend

import sqlite3
import os
from datetime import datetime
from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional
import json

app = FastAPI(title="资源集 v2")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "resources.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS libraries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            slug TEXT NOT NULL UNIQUE,
            description TEXT DEFAULT '',
            icon TEXT DEFAULT '📦',
            color TEXT DEFAULT '#6366f1',
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS resources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            library_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            tags TEXT DEFAULT '[]',
            content_preview TEXT DEFAULT '',
            metadata TEXT DEFAULT '{}',
            priority INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (library_id) REFERENCES libraries(id)
        );

        CREATE TABLE IF NOT EXISTS resource_sets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            set_type TEXT DEFAULT 'basic',
            scene TEXT DEFAULT '其他',
            creator TEXT DEFAULT '',
            copywriting TEXT DEFAULT '',
            images TEXT DEFAULT '[]',
            review_status TEXT DEFAULT 'draft',
            review_by TEXT DEFAULT '',
            reviewed_at TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS set_resources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            set_id INTEGER NOT NULL,
            resource_id INTEGER NOT NULL,
            sort_order INTEGER DEFAULT 0,
            priority TEXT DEFAULT 'medium',
            added_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (set_id) REFERENCES resource_sets(id) ON DELETE CASCADE,
            FOREIGN KEY (resource_id) REFERENCES resources(id),
            UNIQUE(set_id, resource_id)
        );

        CREATE TABLE IF NOT EXISTS combinations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            scene TEXT DEFAULT '其他',
            creator TEXT DEFAULT '',
            tags TEXT DEFAULT '[]',
            status TEXT DEFAULT 'online',
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS combination_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            combination_id INTEGER NOT NULL,
            resource_id INTEGER NOT NULL,
            role TEXT DEFAULT '主要',
            FOREIGN KEY (combination_id) REFERENCES combinations(id) ON DELETE CASCADE,
            FOREIGN KEY (resource_id) REFERENCES resources(id)
        );

        CREATE TABLE IF NOT EXISTS set_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            set_id INTEGER NOT NULL,
            item_type TEXT NOT NULL DEFAULT 'resource',
            item_id INTEGER NOT NULL,
            sort_order INTEGER DEFAULT 0,
            priority TEXT DEFAULT 'medium',
            added_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (set_id) REFERENCES resource_sets(id) ON DELETE CASCADE
        );
    """)

    # Migrations for existing DBs
    _migrate(conn)

    # Seed data if empty
    if conn.execute("SELECT COUNT(*) FROM libraries").fetchone()[0] == 0:
        seed_data(conn)

    # Migrate set_resources → set_items
    if conn.execute("SELECT COUNT(*) FROM set_items").fetchone()[0] == 0:
        rows = conn.execute("SELECT * FROM set_resources").fetchall()
        for r in rows:
            conn.execute(
                "INSERT INTO set_items (set_id, item_type, item_id, sort_order, priority, added_at) VALUES (?,?,?,?,?,?)",
                (r["set_id"], "resource", r["resource_id"], r["sort_order"], r["priority"], r["added_at"]),
            )

    conn.commit()
    conn.close()


def _migrate(conn):
    """Add new columns to existing tables if they don't exist."""
    # Check and add columns to resource_sets
    existing = {r["name"] for r in conn.execute("PRAGMA table_info(resource_sets)").fetchall()}
    if "set_type" not in existing:
        conn.execute("ALTER TABLE resource_sets ADD COLUMN set_type TEXT DEFAULT 'basic'")
    if "scene" not in existing:
        conn.execute("ALTER TABLE resource_sets ADD COLUMN scene TEXT DEFAULT '其他'")
    if "creator" not in existing:
        conn.execute("ALTER TABLE resource_sets ADD COLUMN creator TEXT DEFAULT ''")
    if "copywriting" not in existing:
        conn.execute("ALTER TABLE resource_sets ADD COLUMN copywriting TEXT DEFAULT ''")
    if "images" not in existing:
        conn.execute("ALTER TABLE resource_sets ADD COLUMN images TEXT DEFAULT '[]'")
    if "review_status" not in existing:
        conn.execute("ALTER TABLE resource_sets ADD COLUMN review_status TEXT DEFAULT 'draft'")
    if "review_by" not in existing:
        conn.execute("ALTER TABLE resource_sets ADD COLUMN review_by TEXT DEFAULT ''")
    if "reviewed_at" not in existing:
        conn.execute("ALTER TABLE resource_sets ADD COLUMN reviewed_at TEXT DEFAULT ''")

    # Check and add columns to combinations
    existing_c = {r["name"] for r in conn.execute("PRAGMA table_info(combinations)").fetchall()}
    if "scene" not in existing_c:
        conn.execute("ALTER TABLE combinations ADD COLUMN scene TEXT DEFAULT '其他'")
    if "creator" not in existing_c:
        conn.execute("ALTER TABLE combinations ADD COLUMN creator TEXT DEFAULT ''")
    if "tags" not in existing_c:
        conn.execute("ALTER TABLE combinations ADD COLUMN tags TEXT DEFAULT '[]'")
    if "status" not in existing_c:
        conn.execute("ALTER TABLE combinations ADD COLUMN status TEXT DEFAULT 'online'")

    conn.commit()


SCENES = ["云职场", "权益主页", "企微群发", "微主页", "其他"]


def seed_data(conn):
    libraries = [
        ("产品库", "products", "产品方案、SKU、定价策略等产品资源", "📦", "#6366f1"),
        ("功能库", "features", "功能模块、技术方案、API文档", "⚙️", "#06b6d4"),
        ("活动库", "activities", "营销活动、推广方案、促销策略", "🎯", "#f59e0b"),
        ("知识库", "knowledge", "行业知识、研究报告、最佳实践", "📚", "#10b981"),
        ("内容库", "content", "文章、视频、图片、素材内容", "🎨", "#ec4899"),
    ]
    for name, slug, desc, icon, color in libraries:
        conn.execute(
            "INSERT INTO libraries (name, slug, description, icon, color) VALUES (?,?,?,?,?)",
            (name, slug, desc, icon, color),
        )

    resources = [
        # 产品库
        (1, "企业版CRM方案", "面向中大型企业的客户关系管理解决方案，含销售自动化与数据分析", '["CRM","企业版","SaaS"]', "定价：¥2999/月\n功能模块：销售管理、客户分析、自动化营销", '{"type":"product","version":"3.2"}'),
        (1, "智能客服机器人", "AI驱动的客服解决方案，支持多渠道接入和知识库管理", '["AI","客服","SaaS"]', "支持：微信/网页/APP多端\n准确率：95%+\n日均处理：10万+会话", '{"type":"product","version":"2.1"}'),
        (1, "数据分析平台Pro", "企业级数据分析平台，支持可视化报表和实时监控", '["数据分析","BI","企业版"]', "数据源：50+种\n可视化图表：100+种\n实时更新：支持", '{"type":"product","version":"4.0"}'),
        (1, "移动办公套件", "集成即时通讯、文档协作、视频会议的一体化办公平台", '["协作","移动端","SaaS"]', "月活用户：500万+\n支持平台：iOS/Android/Web\n数据加密：AES-256", '{"type":"product","version":"5.1"}'),
        (1, "电商中台系统", "统一订单、库存、物流管理的电商中台解决方案", '["电商","中台","企业版"]', "日处理订单：千万级\nSKU管理：无限量\n对接平台：天猫/京东/抖音", '{"type":"product","version":"3.0"}'),
        (1, "低代码开发平台", "可视化搭建企业应用，拖拽式UI设计+流程编排", '["低代码","开发","SaaS"]', "组件库：500+个\n模板市场：200+套\nAPI接口：开放", '{"type":"product","version":"2.8"}'),
        # 功能库
        (2, "实时数据同步引擎", "支持多数据源间的实时同步，延迟<100ms", '["数据同步","实时","引擎"]', "支持数据库：MySQL/PostgreSQL/MongoDB\n同步延迟：<100ms\n吞吐量：10万条/秒", '{"category":"infrastructure","status":"stable"}'),
        (2, "智能推荐算法", "基于用户行为的个性化推荐算法模块", '["AI","推荐","算法"]', "算法类型：协同过滤/深度学习\nA/B测试：内置\n冷启动：支持", '{"category":"algorithm","status":"stable"}'),
        (2, "统一权限管理", "RBAC+ABAC混合权限模型，支持细粒度授权", '["权限","安全","RBAC"]', "权限粒度：API级别\n认证方式：OAuth2.0/SAML\n审计日志：完整", '{"category":"security","status":"stable"}'),
        (2, "消息推送中心", "多通道消息推送服务，支持短信/邮件/推送/站内信", '["消息","推送","多通道"]', "通道：短信/邮件/App推送/WebSocket\n日推送量：亿级\n模板管理：内置", '{"category":"service","status":"stable"}'),
        (2, "支付网关模块", "统一支付接口，支持微信/支付宝/银联等", '["支付","网关","金融"]', "支付方式：微信/支付宝/银联/信用卡\n结算周期：T+1\n费率：0.38%起", '{"category":"service","status":"stable"}'),
        # 活动库
        (3, "618大促方案", "年中大促整体方案，含预热/爆发/返场三阶段策略", '["大促","618","电商"]', "周期：6月1日-18日\n预算：50-100万\n预期GMV：3-5倍日常", '{"type":"campaign","stage":"planning"}'),
        (3, "双11营销作战图", "双十一全渠道营销作战图，含流量/转化/客单价策略", '["双11","营销","全渠道"]', "覆盖渠道：天猫/京东/抖音/私域\n营销工具：满减/秒杀/直播\n目标ROI：1:5+", '{"type":"campaign","stage":"execution"}'),
        (3, "新品首发活动模板", "新品上市标准化活动模板，快速复用", '["新品","首发","模板"]', "流程：预热→发布→首销→复盘\n素材包：含海报/视频/文案\n历史数据：平均CTR 8.5%", '{"type":"template","stage":"ready"}'),
        (3, "会员日营销方案", "月度会员日专属优惠和权益体系", '["会员","营销","月度"]', "会员等级：银/金/钻石\n权益类型：折扣/赠品/免邮\n复购提升：+35%", '{"type":"campaign","stage":"recurring"}'),
        (3, "裂变拉新活动", "社交裂变活动方案，含奖励机制和反作弊策略", '["裂变","拉新","社交"]', "裂变层级：2级\n奖励机制：积分+优惠券\n反作弊：设备指纹+行为分析", '{"type":"campaign","stage":"ready"}'),
        # 知识库
        (4, "2024中国SaaS行业报告", "深度分析中国SaaS市场规模、竞争格局和未来趋势", '["报告","SaaS","行业分析"]', "页数：120页\n数据来源：上市公司财报/行业调研\n核心发现：2024年市场规模达800亿", '{"source":"行业研究","year":2024}'),
        (4, "AI大模型应用白皮书", "大模型在企业应用中的最佳实践和落地指南", '["AI","大模型","白皮书"]', "覆盖场景：客服/营销/研发/运营\n成本分析：含ROI测算模型\n案例：10+头部企业", '{"source":"技术研究","year":2024}'),
        (4, "私域运营方法论", "私域流量运营的系统方法论和工具矩阵", '["私域","运营","方法"]', "核心模型：AARRR→RARRA\n工具：SCRM/CDP/MA\n案例：30+品牌", '{"source":"运营研究","year":2023}'),
        (4, "数据安全合规指南", "个人信息保护法/PIPL合规操作手册", '["合规","数据安全","法律"]', "法规覆盖：PIPL/GDPR/DSL\n合规清单：20+检查项\n处罚案例：含分析", '{"source":"法务研究","year":2024}'),
        (4, "产品经理能力模型", "产品经理能力矩阵和成长路径图", '["产品经理","能力","成长"]', "能力维度：7大\n等级：P1-P8\n评估工具：含自评表", '{"source":"人才发展","year":2024}'),
        # 内容库
        (5, "品牌形象宣传片", "企业品牌宣传视频素材，含多个版本", '["视频","品牌","宣传"]', "时长：30s/60s/90s\n分辨率：4K\n语言：中英双语\n格式：MP4/MOV", '{"format":"video","duration":"90s"}'),
        (5, "产品介绍PPT模板", "统一品牌风格的产品介绍演示文稿模板", '["PPT","模板","产品"]', "页数：25页\n风格：科技蓝\n配图：含素材库\n字体：嵌入", '{"format":"pptx","pages":25}'),
        (5, "社交媒体素材包", "适用于各社交平台的品牌推广素材", '["社交媒体","素材","推广"]', "平台：微信/微博/抖音/小红书\n尺寸：适配各平台规范\n数量：50张+", '{"format":"image","count":50}'),
        (5, "客户案例集", "精选客户成功案例，含数据和引用", '["案例","客户","成功"]', "案例数：20个\n行业：金融/零售/制造\n格式：图文+视频", '{"format":"document","cases":20}'),
        (5, "行业白皮书设计稿", "专业白皮书设计模板，含封面/内页/图表样式", '["设计","白皮书","模板"]', "页数：40页\n格式：InDesign/PDF\n风格：专业商务", '{"format":"indesign","pages":40}'),
        (5, "产品操作视频教程", "产品功能操作视频教程系列", '["教程","视频","操作"]', "集数：12集\n时长：5-15分钟/集\n字幕：中文\n格式：MP4 1080p", '{"format":"video","episodes":12}'),
    ]
    conn.executemany(
        "INSERT INTO resources (library_id, title, description, tags, content_preview, metadata) VALUES (?,?,?,?,?,?)",
        resources,
    )

    # Seed combinations
    combinations = [
        ("618大促+电商中台", "618大促营销方案与电商中台系统的组合，适合大促期间快速部署", "其他", "系统"),
        ("智能客服+消息推送", "AI客服与多渠道消息推送的组合，打造智能服务闭环", "其他", "系统"),
    ]
    for name, desc, scene, creator in combinations:
        conn.execute(
            "INSERT INTO combinations (name, description, scene, creator) VALUES (?,?,?,?)",
            (name, desc, scene, creator),
        )

    combo_items = [
        (1, 13, "主要"),   # 618大促方案(活动库)
        (1, 5, "辅助"),    # 电商中台系统(产品库)
        (2, 2, "主要"),    # 智能客服机器人(产品库)
        (2, 10, "辅助"),   # 消息推送中心(功能库)
    ]
    for cid, rid, role in combo_items:
        conn.execute(
            "INSERT INTO combination_items (combination_id, resource_id, role) VALUES (?,?,?)",
            (cid, rid, role),
        )

    conn.commit()


# ===== Pydantic Models =====

class ResourceBase(BaseModel):
    library_id: int
    title: str
    description: str = ""
    tags: str = "[]"
    content_preview: str = ""
    metadata: str = "{}"
    priority: int = 0


class ResourceCreate(ResourceBase):
    pass


class SetCreate(BaseModel):
    name: str
    description: str = ""
    set_type: str = "basic"  # 'basic' | 'combo'
    scene: str = "其他"
    creator: str = ""
    copywriting: str = ""
    images: str = "[]"


class SetUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    set_type: Optional[str] = None
    scene: Optional[str] = None
    creator: Optional[str] = None
    copywriting: Optional[str] = None
    images: Optional[str] = None


class SetItemAdd(BaseModel):
    item_type: str = "resource"  # 'resource' | 'combination'
    item_id: int
    priority: str = "medium"


class SetBulkAdd(BaseModel):
    item_type: str = "resource"
    item_ids: list[int]
    priority: str = "medium"


class CombinationCreate(BaseModel):
    name: str
    description: str = ""
    scene: str = "其他"
    creator: str = ""
    tags: str = "[]"
    resource_ids: list[int] = []  # 2-10


class CombinationUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    scene: Optional[str] = None
    creator: Optional[str] = None
    tags: Optional[str] = None
    resource_ids: Optional[list[int]] = None


class ReorderItem(BaseModel):
    item_type: str
    item_id: int


# ===== API Endpoints =====

@app.get("/api/libraries")
def list_libraries():
    conn = get_db()
    rows = conn.execute("SELECT * FROM libraries ORDER BY id").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.get("/api/resources")
def search_resources(
    search: str = "",
    library_ids: str = "",
    tags: str = "",
    limit: int = 200,
):
    conn = get_db()
    query = """
        SELECT r.*, l.name as library_name, l.icon as library_icon, l.color as library_color
        FROM resources r
        JOIN libraries l ON r.library_id = l.id
        WHERE 1=1
    """
    params = []

    if search:
        query += " AND (r.title LIKE ? OR r.description LIKE ? OR r.tags LIKE ?)"
        s = f"%{search}%"
        params.extend([s, s, s])

    if library_ids:
        ids = [int(x) for x in library_ids.split(",") if x.strip()]
        if ids:
            placeholders = ",".join("?" * len(ids))
            query += f" AND r.library_id IN ({placeholders})"
            params.extend(ids)

    if tags:
        for tag in tags.split(","):
            tag = tag.strip()
            if tag:
                query += " AND r.tags LIKE ?"
                params.append(f"%{tag}%")

    query += " ORDER BY r.priority DESC, r.created_at DESC LIMIT ?"
    params.append(limit)

    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.get("/api/resources/{resource_id}")
def get_resource(resource_id: int):
    conn = get_db()
    row = conn.execute(
        """SELECT r.*, l.name as library_name, l.icon as library_icon, l.color as library_color
           FROM resources r JOIN libraries l ON r.library_id = l.id
           WHERE r.id = ?""",
        (resource_id,),
    ).fetchone()
    conn.close()
    if not row:
        raise HTTPException(404, "Resource not found")
    return dict(row)


# ===== Scenes =====

@app.get("/api/scenes")
def list_scenes():
    return SCENES


# ===== Resource Sets =====

@app.get("/api/sets")
def list_sets(search: str = "", scene: str = ""):
    conn = get_db()
    query = """
        SELECT s.*, COUNT(si.id) as resource_count
        FROM resource_sets s
        LEFT JOIN set_items si ON s.id = si.set_id
        WHERE 1=1
    """
    params = []
    if search:
        query += " AND s.name LIKE ?"
        params.append(f"%{search}%")
    if scene:
        query += " AND s.scene = ?"
        params.append(scene)
    query += " GROUP BY s.id ORDER BY s.updated_at DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/api/sets")
def create_set(data: SetCreate):
    if data.set_type not in ("basic", "combo"):
        raise HTTPException(400, "set_type must be 'basic' or 'combo'")
    if data.scene not in SCENES:
        raise HTTPException(400, f"scene must be one of {SCENES}")

    conn = get_db()
    cursor = conn.execute(
        "INSERT INTO resource_sets (name, description, set_type, scene, creator, copywriting, images) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (data.name, data.description, data.set_type, data.scene, data.creator, data.copywriting, data.images),
    )
    conn.commit()
    set_id = cursor.lastrowid
    row = conn.execute("SELECT * FROM resource_sets WHERE id = ?", (set_id,)).fetchone()
    conn.close()
    return dict(row)


@app.get("/api/sets/{set_id}")
def get_set(set_id: int):
    conn = get_db()
    s = conn.execute("SELECT * FROM resource_sets WHERE id = ?", (set_id,)).fetchone()
    if not s:
        conn.close()
        raise HTTPException(404, "Set not found")

    items = conn.execute("""
        SELECT si.* FROM set_items si
        WHERE si.set_id = ?
        ORDER BY si.sort_order ASC, si.added_at ASC
    """, (set_id,)).fetchall()

    result = dict(s)
    result_items = []
    for item in items:
        di = dict(item)
        if di["item_type"] == "resource":
            res = conn.execute(
                """SELECT r.*, l.name as library_name, l.icon as library_icon, l.color as library_color
                   FROM resources r JOIN libraries l ON r.library_id = l.id
                   WHERE r.id = ?""",
                (di["item_id"],),
            ).fetchone()
            if res:
                di["detail"] = dict(res)
        elif di["item_type"] == "combination":
            combo = conn.execute("SELECT * FROM combinations WHERE id = ?", (di["item_id"],)).fetchone()
            if combo:
                cd = dict(combo)
                combo_resources = conn.execute("""
                    SELECT r.*, l.name as library_name, l.icon as library_icon, l.color as library_color, ci.role
                    FROM combination_items ci
                    JOIN resources r ON ci.resource_id = r.id
                    JOIN libraries l ON r.library_id = l.id
                    WHERE ci.combination_id = ?
                """, (di["item_id"],)).fetchall()
                cd["resources"] = [dict(r) for r in combo_resources]
                cd["resource_count"] = len(cd["resources"])
                di["detail"] = cd
        result_items.append(di)
    result["items"] = result_items

    conn.close()
    return result


@app.put("/api/sets/{set_id}")
def update_set(set_id: int, data: SetUpdate):
    conn = get_db()
    existing = conn.execute("SELECT * FROM resource_sets WHERE id = ?", (set_id,)).fetchone()
    if not existing:
        conn.close()
        raise HTTPException(404, "Set not found")

    updates = {}
    if data.name is not None:
        updates["name"] = data.name
    if data.description is not None:
        updates["description"] = data.description
    if data.set_type is not None:
        if data.set_type not in ("basic", "combo"):
            conn.close()
            raise HTTPException(400, "set_type must be 'basic' or 'combo'")
        updates["set_type"] = data.set_type
    if data.scene is not None:
        if data.scene not in SCENES:
            conn.close()
            raise HTTPException(400, f"scene must be one of {SCENES}")
        updates["scene"] = data.scene
    if data.creator is not None:
        updates["creator"] = data.creator
    if data.copywriting is not None:
        updates["copywriting"] = data.copywriting
    if data.images is not None:
        updates["images"] = data.images

    if updates:
        set_clause = ", ".join(f"{k}=?" for k in updates)
        values = list(updates.values()) + [set_id]
        conn.execute(
            f"UPDATE resource_sets SET {set_clause}, updated_at=datetime('now') WHERE id=?",
            values,
        )

    conn.commit()
    row = conn.execute("SELECT * FROM resource_sets WHERE id = ?", (set_id,)).fetchone()
    conn.close()
    return dict(row)


@app.delete("/api/sets/{set_id}")
def delete_set(set_id: int):
    conn = get_db()
    conn.execute("DELETE FROM resource_sets WHERE id = ?", (set_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


# ===== Set Items =====

@app.post("/api/sets/{set_id}/items")
def add_item_to_set(set_id: int, data: SetItemAdd):
    conn = get_db()
    max_order = conn.execute(
        "SELECT COALESCE(MAX(sort_order), -1) FROM set_items WHERE set_id = ?",
        (set_id,),
    ).fetchone()[0]

    conn.execute(
        "INSERT INTO set_items (set_id, item_type, item_id, sort_order, priority) VALUES (?,?,?,?,?)",
        (set_id, data.item_type, data.item_id, max_order + 1, data.priority),
    )
    if data.item_type == "resource":
        conn.execute(
            "INSERT OR IGNORE INTO set_resources (set_id, resource_id, sort_order, priority) VALUES (?,?,?,?)",
            (set_id, data.item_id, max_order + 1, data.priority),
        )
    conn.execute(
        "UPDATE resource_sets SET updated_at=datetime('now') WHERE id=?",
        (set_id,),
    )
    conn.commit()
    conn.close()
    return get_set(set_id)


@app.post("/api/sets/{set_id}/items/bulk")
def bulk_add_items(set_id: int, data: SetBulkAdd):
    conn = get_db()
    max_order = conn.execute(
        "SELECT COALESCE(MAX(sort_order), -1) FROM set_items WHERE set_id = ?",
        (set_id,),
    ).fetchone()[0]

    for i, item_id in enumerate(data.item_ids):
        order = max_order + 1 + i
        conn.execute(
            "INSERT OR IGNORE INTO set_items (set_id, item_type, item_id, sort_order, priority) VALUES (?,?,?,?,?)",
            (set_id, data.item_type, item_id, order, data.priority),
        )
        if data.item_type == "resource":
            conn.execute(
                "INSERT OR IGNORE INTO set_resources (set_id, resource_id, sort_order, priority) VALUES (?,?,?,?)",
                (set_id, item_id, order, data.priority),
            )

    conn.execute("UPDATE resource_sets SET updated_at=datetime('now') WHERE id=?", (set_id,))
    conn.commit()
    conn.close()
    return get_set(set_id)


@app.delete("/api/sets/{set_id}/items/{item_type}/{item_id}")
def remove_item_from_set(set_id: int, item_type: str, item_id: int):
    conn = get_db()
    conn.execute(
        "DELETE FROM set_items WHERE set_id=? AND item_type=? AND item_id=?",
        (set_id, item_type, item_id),
    )
    if item_type == "resource":
        conn.execute(
            "DELETE FROM set_resources WHERE set_id=? AND resource_id=?",
            (set_id, item_id),
        )
    conn.execute(
        "UPDATE resource_sets SET updated_at=datetime('now') WHERE id=?",
        (set_id,),
    )
    conn.commit()
    conn.close()
    return {"ok": True}


@app.put("/api/sets/{set_id}/items/reorder")
def reorder_items(set_id: int, data: list[ReorderItem]):
    conn = get_db()
    for i, item in enumerate(data):
        conn.execute(
            "UPDATE set_items SET sort_order=? WHERE set_id=? AND item_type=? AND item_id=?",
            (i, set_id, item.item_type, item.item_id),
        )
        if item.item_type == "resource":
            conn.execute(
                "UPDATE set_resources SET sort_order=? WHERE set_id=? AND resource_id=?",
                (i, set_id, item.item_id),
            )
    conn.execute("UPDATE resource_sets SET updated_at=datetime('now') WHERE id=?", (set_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


# ===== Combinations CRUD =====

@app.get("/api/combinations")
def list_combinations(search: str = "", scene: str = ""):
    conn = get_db()
    query = """
        SELECT c.*, COUNT(ci.id) as resource_count
        FROM combinations c
        LEFT JOIN combination_items ci ON c.id = ci.combination_id
        WHERE 1=1
    """
    params = []
    if search:
        query += " AND c.name LIKE ?"
        params.append(f"%{search}%")
    if scene:
        query += " AND c.scene = ?"
        params.append(scene)
    query += " GROUP BY c.id ORDER BY c.created_at DESC"
    rows = conn.execute(query, params).fetchall()

    # Load resources for each combination
    result = []
    for row in rows:
        d = dict(row)
        resources = conn.execute("""
            SELECT r.*, l.name as library_name, l.icon as library_icon, l.color as library_color, ci.role
            FROM combination_items ci
            JOIN resources r ON ci.resource_id = r.id
            JOIN libraries l ON r.library_id = l.id
            WHERE ci.combination_id = ?
        """, (d["id"],)).fetchall()
        d["resources"] = [dict(r) for r in resources]
        result.append(d)

    conn.close()
    return result


@app.post("/api/combinations")
def create_combination(data: CombinationCreate):
    if not (2 <= len(data.resource_ids) <= 10):
        raise HTTPException(400, "资源组合必须包含2~10个资源")
    if data.scene not in SCENES:
        raise HTTPException(400, f"scene must be one of {SCENES}")

    conn = get_db()
    cursor = conn.execute(
        "INSERT INTO combinations (name, description, scene, creator, tags) VALUES (?,?,?,?,?)",
        (data.name, data.description, data.scene, data.creator, data.tags),
    )
    combo_id = cursor.lastrowid
    # First resource as '主要', rest as '辅助'
    for i, rid in enumerate(data.resource_ids):
        role = "主要" if i == 0 else f"资源{i+1}"
        conn.execute(
            "INSERT INTO combination_items (combination_id, resource_id, role) VALUES (?,?,?)",
            (combo_id, rid, role),
        )
    conn.commit()

    row = conn.execute("SELECT * FROM combinations WHERE id = ?", (combo_id,)).fetchone()
    d = dict(row)
    resources = conn.execute("""
        SELECT r.*, l.name as library_name, l.icon as library_icon, l.color as library_color, ci.role
        FROM combination_items ci
        JOIN resources r ON ci.resource_id = r.id
        JOIN libraries l ON r.library_id = l.id
        WHERE ci.combination_id = ?
    """, (combo_id,)).fetchall()
    d["resources"] = [dict(r) for r in resources]
    d["resource_count"] = len(d["resources"])
    conn.close()
    return d


@app.get("/api/combinations/{combo_id}")
def get_combination(combo_id: int):
    conn = get_db()
    combo = conn.execute("SELECT * FROM combinations WHERE id = ?", (combo_id,)).fetchone()
    if not combo:
        conn.close()
        raise HTTPException(404, "Combination not found")

    d = dict(combo)
    resources = conn.execute("""
        SELECT r.*, l.name as library_name, l.icon as library_icon, l.color as library_color, ci.role
        FROM combination_items ci
        JOIN resources r ON ci.resource_id = r.id
        JOIN libraries l ON r.library_id = l.id
        WHERE ci.combination_id = ?
    """, (combo_id,)).fetchall()
    d["resources"] = [dict(r) for r in resources]
    d["resource_count"] = len(d["resources"])
    conn.close()
    return d


@app.put("/api/combinations/{combo_id}")
def update_combination(combo_id: int, data: CombinationUpdate):
    conn = get_db()
    existing = conn.execute("SELECT * FROM combinations WHERE id = ?", (combo_id,)).fetchone()
    if not existing:
        conn.close()
        raise HTTPException(404, "Combination not found")

    updates = {}
    if data.name is not None:
        updates["name"] = data.name
    if data.description is not None:
        updates["description"] = data.description
    if data.scene is not None:
        if data.scene not in SCENES:
            conn.close()
            raise HTTPException(400, f"scene must be one of {SCENES}")
        updates["scene"] = data.scene
    if data.creator is not None:
        updates["creator"] = data.creator
    if data.tags is not None:
        updates["tags"] = data.tags

    if updates:
        set_clause = ", ".join(f"{k}=?" for k in updates)
        values = list(updates.values()) + [combo_id]
        conn.execute(f"UPDATE combinations SET {set_clause} WHERE id=?", values)

    # Update resources if provided
    if data.resource_ids is not None:
        if not (2 <= len(data.resource_ids) <= 10):
            conn.close()
            raise HTTPException(400, "资源组合必须包含2~10个资源")
        conn.execute("DELETE FROM combination_items WHERE combination_id=?", (combo_id,))
        for i, rid in enumerate(data.resource_ids):
            role = "主要" if i == 0 else f"资源{i+1}"
            conn.execute(
                "INSERT INTO combination_items (combination_id, resource_id, role) VALUES (?,?,?)",
                (combo_id, rid, role),
            )

    conn.commit()
    row = conn.execute("SELECT * FROM combinations WHERE id = ?", (combo_id,)).fetchone()
    d = dict(row)
    resources = conn.execute("""
        SELECT r.*, l.name as library_name, l.icon as library_icon, l.color as library_color, ci.role
        FROM combination_items ci
        JOIN resources r ON ci.resource_id = r.id
        JOIN libraries l ON r.library_id = l.id
        WHERE ci.combination_id = ?
    """, (combo_id,)).fetchall()
    d["resources"] = [dict(r) for r in resources]
    d["resource_count"] = len(d["resources"])
    conn.close()
    return d


@app.delete("/api/combinations/{combo_id}")
def delete_combination(combo_id: int):
    conn = get_db()
    conn.execute("DELETE FROM combinations WHERE id = ?", (combo_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


# ===== Combo Toggle & Set Review =====

@app.post("/api/combinations/{combo_id}/toggle")
def toggle_combo_status(combo_id: int):
    conn = get_db()
    c = conn.execute("SELECT status FROM combinations WHERE id = ?", (combo_id,)).fetchone()
    if not c:
        conn.close()
        raise HTTPException(404, "Combination not found")
    new_status = "offline" if c["status"] == "online" else "online"
    conn.execute("UPDATE combinations SET status = ? WHERE id = ?", (new_status, combo_id))
    conn.commit()
    conn.close()
    return {"ok": True, "status": new_status}


@app.post("/api/sets/{set_id}/review")
def review_set(set_id: int, action: str = "approve", reviewer: str = ""):
    """action: 'approve' or 'reject'"""
    if action not in ("approve", "reject"):
        raise HTTPException(400, "action must be 'approve' or 'reject'")
    conn = get_db()
    s = conn.execute("SELECT * FROM resource_sets WHERE id = ?", (set_id,)).fetchone()
    if not s:
        conn.close()
        raise HTTPException(404, "Set not found")
    new_status = "approved" if action == "approve" else "rejected"
    conn.execute(
        "UPDATE resource_sets SET review_status=?, review_by=?, reviewed_at=datetime('now') WHERE id=?",
        (new_status, reviewer, set_id),
    )
    conn.commit()
    conn.close()
    return {"ok": True, "review_status": new_status}


# ===== Combo Set Constraint Check =====

@app.get("/api/combinations/resource-counts")
def get_combo_resource_counts():
    """Return {combo_id: resource_count} for validation."""
    conn = get_db()
    rows = conn.execute("""
        SELECT c.id, COUNT(ci.id) as cnt
        FROM combinations c
        LEFT JOIN combination_items ci ON c.id = ci.combination_id
        GROUP BY c.id
    """).fetchall()
    conn.close()
    return {r["id"]: r["cnt"] for r in rows}


# ===== Image Upload =====
import re
import shutil
from fastapi import UploadFile, File

UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


@app.post("/api/upload/image")
async def upload_image(file: UploadFile = File(...)):
    """Upload an image. Filename must not contain Chinese characters."""
    filename = file.filename or "unnamed"
    # Check for Chinese characters
    if re.search(r'[\u4e00-\u9fff]', filename):
        raise HTTPException(400, "图片名称不能包含中文字符，请重命名后再上传")
    # Save
    safe_name = re.sub(r'[^\w.\-]', '_', filename)
    filepath = os.path.join(UPLOAD_DIR, safe_name)
    # Avoid overwrite
    base, ext = os.path.splitext(safe_name)
    counter = 1
    while os.path.exists(filepath):
        filepath = os.path.join(UPLOAD_DIR, f"{base}_{counter}{ext}")
        counter += 1
    with open(filepath, "wb") as f:
        shutil.copyfileobj(file.file, f)
    return {"ok": True, "path": filepath, "filename": os.path.basename(filepath)}


@app.get("/api/uploads/{filename}")
def serve_upload(filename: str):
    filepath = os.path.join(UPLOAD_DIR, filename)
    if not os.path.exists(filepath):
        raise HTTPException(404, "File not found")
    from fastapi.responses import FileResponse as FR
    return FR(filepath)


# ===== Static Files =====

@app.get("/")
def index():
    return FileResponse(os.path.join(BASE_DIR, "static", "index.html"),
                        headers={"Cache-Control": "no-cache, no-store, must-revalidate"})


# ===== Startup =====
init_db()

if __name__ == "__main__":
    import uvicorn, os
    port = int(os.environ.get("PORT", 8767))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")
