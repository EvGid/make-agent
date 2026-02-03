"""
Публикация в WordPress через REST API.
"""
import base64
from pathlib import Path
from typing import Optional
from dataclasses import dataclass

import requests

from .config import WP_BASE_URL, WP_USER, WP_APP_PASSWORD, POST_STATUS


@dataclass
class WPResult:
    """Результат публикации в WordPress."""
    success: bool
    post_id: Optional[int] = None
    media_id: Optional[int] = None
    error: Optional[str] = None


def get_auth_header() -> dict:
    """Получить заголовок авторизации."""
    credentials = f"{WP_USER}:{WP_APP_PASSWORD}"
    token = base64.b64encode(credentials.encode()).decode()
    return {"Authorization": f"Basic {token}"}


def upload_media(image_path: str, title: str = "") -> Optional[int]:
    """
    Загрузить медиа файл в WordPress.
    Возвращает media_id или None.
    """
    try:
        path = Path(image_path)
        if not path.exists():
            print(f"Файл не найден: {image_path}")
            return None
        
        # Определяем MIME тип
        mime_types = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".gif": "image/gif",
            ".webp": "image/webp",
        }
        mime_type = mime_types.get(path.suffix.lower(), "image/jpeg")
        
        # Загружаем файл
        url = f"{WP_BASE_URL.rstrip('/')}/wp-json/wp/v2/media"
        headers = get_auth_header()
        headers["Content-Disposition"] = f'attachment; filename="{path.name}"'
        headers["Content-Type"] = mime_type
        
        with open(path, "rb") as f:
            response = requests.post(url, headers=headers, data=f, timeout=60)
        
        response.raise_for_status()
        data = response.json()
        
        # Обновляем title и alt если указан
        if title and data.get("id"):
            media_id = data["id"]
            update_url = f"{WP_BASE_URL.rstrip('/')}/wp-json/wp/v2/media/{media_id}"
            requests.post(
                update_url,
                headers=get_auth_header(),
                json={"title": title, "alt_text": title},
                timeout=30
            )
        
        return data.get("id")
    
    except Exception as e:
        print(f"Ошибка загрузки медиа в WordPress: {e}")
        return None


def create_post(
    title: str,
    content: str,
    excerpt: str = "",
    featured_media: Optional[int] = None,
    status: Optional[str] = None
) -> WPResult:
    """
    Создать пост в WordPress.
    """
    try:
        url = f"{WP_BASE_URL.rstrip('/')}/wp-json/wp/v2/posts"
        headers = get_auth_header()
        headers["Content-Type"] = "application/json"
        
        data = {
            "title": title,
            "content": content,
            "status": status or POST_STATUS,
        }
        
        if excerpt:
            data["excerpt"] = excerpt
        
        if featured_media:
            data["featured_media"] = featured_media
        
        response = requests.post(url, headers=headers, json=data, timeout=60)
        response.raise_for_status()
        
        post_data = response.json()
        return WPResult(
            success=True,
            post_id=post_data.get("id"),
            media_id=featured_media
        )
    
    except Exception as e:
        return WPResult(success=False, error=str(e))


def publish_wp(
    title: str,
    html_content: str,
    excerpt: str,
    image_path: Optional[str]
) -> WPResult:
    """
    Полный цикл публикации в WordPress:
    1. Загрузка медиа
    2. Создание поста
    """
    media_id = None
    
    # Загружаем изображение если есть
    if image_path:
        media_id = upload_media(image_path, title)
    
    # Создаём пост
    result = create_post(
        title=title,
        content=html_content,
        excerpt=excerpt,
        featured_media=media_id
    )
    
    result.media_id = media_id
    return result
