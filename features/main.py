#!/usr/bin/env python3
"""
手机银行功能库后台管理系统 — Backend API v2.1
FastAPI + SQLite

Channel types:
  - 'native' : 手机银行native → channel_params, 系统拼接完整链接
  - 'h5'     : H5链接 → link + h5_placeholders (渠道码/渠道名称槽位)
  - 'msy'    : 码上赢 → msy_product_id, 不需要link
"""

import json
import os
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "features.db"
UPLOAD_DIR = BASE_DIR / "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = FastAPI(title="手机银行功能库 v2.1")

CHANNELS = {"native": "手机银行native", "h5": "H5链接", "msy": "码上赢"}


def get_db():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS modules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            code TEXT NOT NULL UNIQUE,
            description TEXT DEFAULT '',
            sort_order INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS features (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            channel TEXT NOT NULL DEFAULT 'native',
            link TEXT DEFAULT '',
            channel_params TEXT DEFAULT '',
            h5_placeholders TEXT DEFAULT '[]',
            msy_product_id TEXT DEFAULT '',
            icon TEXT DEFAULT '',
            status TEXT DEFAULT 'online',
            created_by TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now')),
            updated_by TEXT DEFAULT '',
            updated_at TEXT DEFAULT (datetime('now')),
            deleted_at TEXT DEFAULT NULL
        );

        CREATE TABLE IF NOT EXISTS tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            scenario TEXT DEFAULT '功能标签',
            color TEXT DEFAULT '#6366f1',
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(name, scenario)
        );

        CREATE TABLE IF NOT EXISTS feature_tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            feature_id INTEGER NOT NULL,
            tag_id INTEGER NOT NULL,
            FOREIGN KEY (feature_id) REFERENCES features(id) ON DELETE CASCADE,
            FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE,
            UNIQUE(feature_id, tag_id)
        );

        CREATE TABLE IF NOT EXISTS operation_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            feature_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            operator TEXT DEFAULT '',
            changes TEXT DEFAULT '{}',
            created_at TEXT DEFAULT (datetime('now'))
        );
    """)

    # Seed modules
    if conn.execute("SELECT COUNT(*) FROM modules").fetchone()[0] == 0:
        modules = [
            (1, "常用功能", "common", "用户高频使用的日常功能", 1),
            (2, "热门功能", "hot", "运营推荐的热门功能入口", 2),
            (3, "产品办理", "finance", "理财、贷款、保险等产品办理服务", 3),
            (4, "更多功能", "more", "其他扩展功能", 4),
        ]
        for mid, name, code, desc, so in modules:
            conn.execute(
                "INSERT OR IGNORE INTO modules (id, name, code, description, sort_order) VALUES (?,?,?,?,?)",
                (mid, name, code, desc, so),
            )

    # Seed features
    if conn.execute("SELECT COUNT(*) FROM features").fetchone()[0] == 0:
        features = [
            ("转账汇款", "向他行或本行账户转账", "native", "", "ccb://function/transfer", "[]", "", "online", "system"),
            ("账号查询", "查询卡内余额和交易明细", "native", "", "ccb://function/balance", "[]", "", "online", "system"),
            ("信用卡还款", "信用卡账单查询与还款", "native", "", "ccb://function/credit_repay", "[]", "", "online", "system"),
        ("理财购买", "查看和购买理财产品", "h5", "https://m.ccb.com/wealth/buy", "", json.dumps([{"param":"channelID","name":"渠道"}]), "", "online", "system"),
        ("基金定投", "基金定投计划设置与管理", "h5", "https://m.ccb.com/fund/auto", "", json.dumps([{"param":"channelID","name":"渠道"},{"param":"userID","name":"柜员号"}]), "", "online", "system"),
            ("贷款申请", "在线申请个人贷款产品", "msy", "", "", "[]", "LC20260001", "online", "system"),
            ("保险购买", "浏览和购买保险产品", "msy", "", "", "[]", "LC20260002", "online", "system"),
            ("生活缴费", "水电气、通讯等费用在线缴纳", "native", "", "ccb://function/life_pay", "[]", "", "online", "system"),
        ]
        for f in features:
            conn.execute(
                "INSERT INTO features (name, description, channel, link, channel_params, h5_placeholders, msy_product_id, status, created_by) VALUES (?,?,?,?,?,?,?,?,?)",
                f,
            )

    # Migrate: add scenario column to tags for existing DBs
    existing_cols = {r["name"] for r in conn.execute("PRAGMA table_info(tags)").fetchall()}
    if "scenario" not in existing_cols:
        conn.execute("ALTER TABLE tags ADD COLUMN scenario TEXT DEFAULT '功能标签'")
        # Drop old unique constraint on name alone — SQLite can't do this, ignore

    # Seed tags
    if conn.execute("SELECT COUNT(*) FROM tags").fetchone()[0] == 0:
        tags = [
            ("高频", "功能标签", "#10b981"),
            ("转账", "功能标签", "#6366f1"),
            ("理财", "功能标签", "#f59e0b"),
            ("信贷", "功能标签", "#ef4444"),
            ("缴费", "功能标签", "#06b6d4"),
            ("保险", "功能标签", "#ec4899"),
            ("大促", "活动标签", "#8b5cf6"),
            ("拉新", "活动标签", "#f43f5e"),
            ("会员", "活动标签", "#06b6d4"),
            ("产品集", "资源集标签", "#eab308"),
            ("组合集", "资源集标签", "#ec4899"),
        ]
        for name, scenario, color in tags:
            conn.execute("INSERT INTO tags (name, scenario, color) VALUES (?,?,?)", (name, scenario, color))

    conn.commit()
    conn.close()


# ─── Pydantic Models ───


class FeatureCreate(BaseModel):
    name: str
    description: str = ""
    channel: str = "native"
    link: str = ""
    channel_params: str = ""
    h5_placeholders: str = "[]"
    msy_product_id: str = ""
    icon: str = ""
    tag_ids: list[int] = []
    created_by: str = ""


class FeatureUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    channel: Optional[str] = None
    link: Optional[str] = None
    channel_params: Optional[str] = None
    h5_placeholders: Optional[str] = None
    msy_product_id: Optional[str] = None
    icon: Optional[str] = None
    tag_ids: Optional[list[int]] = None
    updated_by: str = ""


class TagCreate(BaseModel):
    name: str
    scenario: str = "功能标签"
    color: str = "#6366f1"


class TagUpdate(BaseModel):
    name: Optional[str] = None
    scenario: Optional[str] = None
    color: Optional[str] = None


class ModuleCreate(BaseModel):
    name: str
    code: str
    description: str = ""
    sort_order: int = 0


class ModuleUpdate(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    description: Optional[str] = None
    sort_order: Optional[int] = None


# ─── Helpers ───


def _ensure_channel(channel: str):
    if channel not in CHANNELS:
        raise HTTPException(400, f"channel must be one of {list(CHANNELS.keys())}")


def _feature_row_to_dict(row, conn=None) -> dict:
    d = dict(row)
    if conn:
        tag_rows = conn.execute(
            """SELECT t.* FROM tags t
               JOIN feature_tags ft ON t.id = ft.tag_id
               WHERE ft.feature_id = ?""",
            (d["id"],),
        ).fetchall()
        d["tags"] = [dict(tr) for tr in tag_rows]
    return d


def _log(conn, feature_id: int, action: str, operator: str = "", changes: str = "{}"):
    conn.execute(
        "INSERT INTO operation_logs (feature_id, action, operator, changes) VALUES (?,?,?,?)",
        (feature_id, action, operator, changes),
    )


# ─── Features API ───


@app.get("/api/features")
def list_features(
    search: str = "",
    channel: str = "",
    status: str = "",
    tag_id: int = 0,
    limit: int = 200,
):
    conn = get_db()
    query = """
        SELECT f.* FROM features f
        WHERE f.deleted_at IS NULL
    """
    params = []

    if search:
        query += " AND (f.name LIKE ? OR f.description LIKE ?)"
        s = f"%{search}%"
        params.extend([s, s])
    if channel:
        query += " AND f.channel = ?"
        params.append(channel)
    if status:
        query += " AND f.status = ?"
        params.append(status)
    if tag_id:
        query += " AND f.id IN (SELECT feature_id FROM feature_tags WHERE tag_id = ?)"
        params.append(tag_id)

    query += " ORDER BY f.updated_at DESC LIMIT ?"
    params.append(limit)

    rows = conn.execute(query, params).fetchall()
    result = []
    for row in rows:
        d = _feature_row_to_dict(row, conn)
        result.append(d)
    conn.close()
    return result


@app.post("/api/features")
def create_feature(data: FeatureCreate):
    _ensure_channel(data.channel)
    conn = get_db()

    # Validate channel-specific rules
    if data.channel == "msy" and not data.msy_product_id:
        conn.close()
        raise HTTPException(400, "码上赢渠道必须填写产品ID")
    if data.channel == "native" and not data.channel_params:
        conn.close()
        raise HTTPException(400, "手机银行native渠道必须填写渠道参数")
    if data.channel == "h5" and not data.link:
        conn.close()
        raise HTTPException(400, "H5链接渠道必须填写功能链接")

    cursor = conn.execute(
        """INSERT INTO features (name, description, channel, link, channel_params,
           h5_placeholders, msy_product_id, icon, status, created_by)
           VALUES (?,?,?,?,?,?,?,?, 'online', ?)""",
        (data.name, data.description, data.channel,
         data.link, data.channel_params, data.h5_placeholders,
         data.msy_product_id, data.icon, data.created_by),
    )
    fid = cursor.lastrowid

    # Save tags
    for tid in data.tag_ids:
        conn.execute(
            "INSERT OR IGNORE INTO feature_tags (feature_id, tag_id) VALUES (?,?)",
            (fid, tid),
        )

    _log(conn, fid, "create", data.created_by)

    conn.commit()
    row = conn.execute("SELECT * FROM features WHERE id = ?", (fid,)).fetchone()
    d = _feature_row_to_dict(row, conn)
    conn.close()
    return d


@app.get("/api/features/{feature_id}")
def get_feature(feature_id: int):
    conn = get_db()
    row = conn.execute("SELECT * FROM features WHERE id = ? AND deleted_at IS NULL", (feature_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(404, "Feature not found")
    d = _feature_row_to_dict(row, conn)
    conn.close()
    return d


@app.put("/api/features/{feature_id}")
def update_feature(feature_id: int, data: FeatureUpdate):
    conn = get_db()
    existing = conn.execute("SELECT * FROM features WHERE id = ? AND deleted_at IS NULL", (feature_id,)).fetchone()
    if not existing:
        conn.close()
        raise HTTPException(404, "Feature not found")

    if data.channel is not None:
        _ensure_channel(data.channel)

    updates = {}
    for field in ["name", "description", "channel", "link", "channel_params",
                   "h5_placeholders", "msy_product_id", "icon"]:
        val = getattr(data, field, None)
        if val is not None:
            updates[field] = val

    if updates:
        set_clause = ", ".join(f"{k}=?" for k in updates)
        values = list(updates.values()) + [feature_id]
        conn.execute(f"UPDATE features SET {set_clause}, updated_at=datetime('now') WHERE id=?", values)

    if data.tag_ids is not None:
        conn.execute("DELETE FROM feature_tags WHERE feature_id = ?", (feature_id,))
        for tid in data.tag_ids:
            conn.execute("INSERT OR IGNORE INTO feature_tags (feature_id, tag_id) VALUES (?,?)", (feature_id, tid))

    # Log changes
    changes = {}
    if data.name is not None and data.name != existing["name"]:
        changes["name"] = {"old": existing["name"], "new": data.name}
    if data.channel is not None and data.channel != existing["channel"]:
        changes["channel"] = {"old": existing["channel"], "new": data.channel}
    if changes:
        _log(conn, feature_id, "update", data.updated_by, json.dumps(changes, ensure_ascii=False))

    conn.commit()
    row = conn.execute("SELECT * FROM features WHERE id = ?", (feature_id,)).fetchone()
    d = _feature_row_to_dict(row, conn)
    conn.close()
    return d


@app.delete("/api/features/{feature_id}")
def delete_feature(feature_id: int):
    """Soft delete"""
    conn = get_db()
    conn.execute(
        "UPDATE features SET deleted_at=datetime('now') WHERE id = ? AND deleted_at IS NULL",
        (feature_id,),
    )
    _log(conn, feature_id, "delete", "")
    conn.commit()
    conn.close()
    return {"ok": True}


@app.post("/api/features/{feature_id}/toggle")
def toggle_feature(feature_id: int):
    conn = get_db()
    row = conn.execute("SELECT status FROM features WHERE id = ? AND deleted_at IS NULL", (feature_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(404, "Feature not found")
    new_status = "offline" if row["status"] == "online" else "online"
    conn.execute("UPDATE features SET status = ?, updated_at=datetime('now') WHERE id = ?", (new_status, feature_id))
    _log(conn, feature_id, "online" if new_status == "online" else "offline", "")
    conn.commit()
    conn.close()
    return {"ok": True, "status": new_status}


# ─── Channel info ───


@app.get("/api/channels")
def list_channels():
    return {k: v for k, v in CHANNELS.items()}


# ─── Tags API ───


@app.get("/api/tags")
def list_tags(scenario: str = ""):
    conn = get_db()
    query = """
        SELECT t.*, COUNT(ft.id) as feature_count
        FROM tags t
        LEFT JOIN feature_tags ft ON t.id = ft.tag_id
        WHERE 1=1
    """
    params = []
    if scenario:
        query += " AND t.scenario = ?"
        params.append(scenario)
    query += " GROUP BY t.id ORDER BY t.scenario, t.name"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.get("/api/scenarios")
def list_scenarios():
    return ["功能标签", "活动标签", "资源集标签"]


@app.post("/api/tags")
def create_tag(data: TagCreate):
    conn = get_db()
    existing = conn.execute("SELECT id FROM tags WHERE name = ? AND scenario = ?", (data.name, data.scenario)).fetchone()
    if existing:
        conn.close()
        raise HTTPException(400, "该场景下标签名称已存在")
    cursor = conn.execute("INSERT INTO tags (name, scenario, color) VALUES (?,?,?)", (data.name, data.scenario, data.color))
    conn.commit()
    tid = cursor.lastrowid
    row = conn.execute("SELECT * FROM tags WHERE id = ?", (tid,)).fetchone()
    conn.close()
    return dict(row)


@app.put("/api/tags/{tag_id}")
def update_tag(tag_id: int, data: TagUpdate):
    conn = get_db()
    existing = conn.execute("SELECT * FROM tags WHERE id = ?", (tag_id,)).fetchone()
    if not existing:
        conn.close()
        raise HTTPException(404, "Tag not found")
    updates = {}
    if data.name is not None:
        updates["name"] = data.name
    if data.scenario is not None:
        updates["scenario"] = data.scenario
    if data.color is not None:
        updates["color"] = data.color
    if updates:
        set_clause = ", ".join(f"{k}=?" for k in updates)
        conn.execute(f"UPDATE tags SET {set_clause} WHERE id = ?", list(updates.values()) + [tag_id])
    conn.commit()
    row = conn.execute("SELECT * FROM tags WHERE id = ?", (tag_id,)).fetchone()
    conn.close()
    return dict(row)


@app.delete("/api/tags/{tag_id}")
def delete_tag(tag_id: int):
    conn = get_db()
    conn.execute("DELETE FROM feature_tags WHERE tag_id = ?", (tag_id,))
    conn.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


# ─── Modules API ───


@app.get("/api/modules")
def list_modules():
    conn = get_db()
    rows = conn.execute("SELECT * FROM modules ORDER BY sort_order").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/api/modules")
def create_module(data: ModuleCreate):
    conn = get_db()
    cursor = conn.execute(
        "INSERT INTO modules (name, code, description, sort_order) VALUES (?,?,?,?)",
        (data.name, data.code, data.description, data.sort_order),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM modules WHERE id = ?", (cursor.lastrowid,)).fetchone()
    conn.close()
    return dict(row)


@app.put("/api/modules/{module_id}")
def update_module(module_id: int, data: ModuleUpdate):
    conn = get_db()
    existing = conn.execute("SELECT * FROM modules WHERE id = ?", (module_id,)).fetchone()
    if not existing:
        conn.close()
        raise HTTPException(404, "Module not found")
    updates = {}
    for field in ["name", "code", "description", "sort_order"]:
        val = getattr(data, field, None)
        if val is not None:
            updates[field] = val
    if updates:
        set_clause = ", ".join(f"{k}=?" for k in updates)
        conn.execute(f"UPDATE modules SET {set_clause} WHERE id = ?", list(updates.values()) + [module_id])
    conn.commit()
    row = conn.execute("SELECT * FROM modules WHERE id = ?", (module_id,)).fetchone()
    conn.close()
    return dict(row)


@app.delete("/api/modules/{module_id}")
def delete_module(module_id: int):
    conn = get_db()
    conn.execute("DELETE FROM modules WHERE id = ?", (module_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


# ─── Operation Logs ───


@app.get("/api/logs")
def list_logs(feature_id: int = 0, limit: int = 100):
    conn = get_db()
    query = """
        SELECT ol.*, f.name as feature_name
        FROM operation_logs ol
        LEFT JOIN features f ON ol.feature_id = f.id
        WHERE 1=1
    """
    params = []
    if feature_id:
        query += " AND ol.feature_id = ?"
        params.append(feature_id)
    query += " ORDER BY ol.created_at DESC LIMIT ?"
    params.append(limit)
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ─── Upload ───


@app.post("/api/upload/image")
async def upload_image(file: UploadFile = File(...)):
    filename = file.filename or "unnamed"
    if re.search(r'[\u4e00-\u9fff]', filename):
        raise HTTPException(400, "图片名称不能包含中文字符，请重命名后再上传")
    safe_name = re.sub(r'[^\w.\-]', '_', filename)
    filepath = UPLOAD_DIR / safe_name
    base, ext = os.path.splitext(safe_name)
    counter = 1
    while filepath.exists():
        filepath = UPLOAD_DIR / f"{base}_{counter}{ext}"
        counter += 1
    with open(filepath, "wb") as f:
        content = await file.read()
        f.write(content)
    return {"ok": True, "path": str(filepath), "filename": os.path.basename(str(filepath))}


@app.get("/api/uploads/{filename}")
def serve_upload(filename: str):
    filepath = UPLOAD_DIR / filename
    if not filepath.exists():
        raise HTTPException(404, "File not found")
    return FileResponse(str(filepath))


# ─── Static ───


@app.get("/")
def index():
    static_index = BASE_DIR / "static" / "index.html"
    return FileResponse(
        str(static_index),
        headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
    )


# ─── Startup ───
init_db()

if __name__ == "__main__":
    import uvicorn, os
    port = int(os.environ.get("PORT", 8768))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")
