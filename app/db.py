"""
SQLite база данных для дедупликации новостей.
"""
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional
from dataclasses import dataclass

from .config import DB_PATH


@dataclass
class NewsItem:
    """Запись о новости в БД."""
    id: Optional[int] = None
    url: str = ""
    final_url: str = ""
    created_at: str = ""
    status: str = "pending"
    wp_post_id: Optional[int] = None
    vk_post_id: Optional[str] = None
    tg_message_id: Optional[int] = None
    image_url: Optional[str] = None
    image_path: Optional[str] = None
    error: Optional[str] = None


def init_db() -> None:
    """Инициализация базы данных."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL,
            final_url TEXT UNIQUE,
            created_at TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            wp_post_id INTEGER,
            vk_post_id TEXT,
            tg_message_id INTEGER,
            image_url TEXT,
            image_path TEXT,
            error TEXT
        )
    """)
    
    # Индекс для быстрого поиска по final_url
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_final_url ON items(final_url)
    """)
    
    # Индекс для поиска по url
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_url ON items(url)
    """)
    
    conn.commit()
    conn.close()


def is_duplicate(url: str, final_url: str) -> bool:
    """
    Проверить, не является ли новость дубликатом.
    Сначала проверяем по final_url, затем по url.
    """
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    
    # Проверяем по final_url
    cursor.execute("SELECT id FROM items WHERE final_url = ?", (final_url,))
    if cursor.fetchone():
        conn.close()
        return True
    
    # Проверяем по url
    cursor.execute("SELECT id FROM items WHERE url = ?", (url,))
    if cursor.fetchone():
        conn.close()
        return True
    
    conn.close()
    return False


def save_item(item: NewsItem) -> int:
    """Сохранить новую запись и вернуть id."""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    
    cursor.execute("""
        INSERT INTO items (url, final_url, created_at, status, wp_post_id, vk_post_id, 
                          tg_message_id, image_url, image_path, error)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        item.url,
        item.final_url,
        item.created_at or datetime.now().isoformat(),
        item.status,
        item.wp_post_id,
        item.vk_post_id,
        item.tg_message_id,
        item.image_url,
        item.image_path,
        item.error
    ))
    
    item_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    return item_id


def update_item(
    item_id: int,
    status: Optional[str] = None,
    wp_post_id: Optional[int] = None,
    vk_post_id: Optional[str] = None,
    tg_message_id: Optional[int] = None,
    image_url: Optional[str] = None,
    image_path: Optional[str] = None,
    error: Optional[str] = None
) -> None:
    """Обновить запись."""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    
    updates = []
    values = []
    
    if status is not None:
        updates.append("status = ?")
        values.append(status)
    if wp_post_id is not None:
        updates.append("wp_post_id = ?")
        values.append(wp_post_id)
    if vk_post_id is not None:
        updates.append("vk_post_id = ?")
        values.append(vk_post_id)
    if tg_message_id is not None:
        updates.append("tg_message_id = ?")
        values.append(tg_message_id)
    if image_url is not None:
        updates.append("image_url = ?")
        values.append(image_url)
    if image_path is not None:
        updates.append("image_path = ?")
        values.append(image_path)
    if error is not None:
        updates.append("error = ?")
        values.append(error)
    
    if updates:
        values.append(item_id)
        cursor.execute(
            f"UPDATE items SET {', '.join(updates)} WHERE id = ?",
            values
        )
        conn.commit()
    
    conn.close()


def get_item_by_url(url: str) -> Optional[NewsItem]:
    """Получить запись по URL."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM items WHERE url = ? OR final_url = ?", (url, url))
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return NewsItem(
            id=row["id"],
            url=row["url"],
            final_url=row["final_url"],
            created_at=row["created_at"],
            status=row["status"],
            wp_post_id=row["wp_post_id"],
            vk_post_id=row["vk_post_id"],
            tg_message_id=row["tg_message_id"],
            image_url=row["image_url"],
            image_path=row["image_path"],
            error=row["error"]
        )
    
    return None


# Инициализируем БД при импорте
init_db()
