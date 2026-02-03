"""
Публикация в VK через API.
"""
from dataclasses import dataclass
from typing import Optional
from pathlib import Path

import requests

from .config import VK_ACCESS_TOKEN, VK_OWNER_ID, VK_API_VERSION


@dataclass
class VKResult:
    """Результат публикации в VK."""
    success: bool
    post_id: Optional[str] = None
    error: Optional[str] = None


def get_wall_upload_server() -> Optional[str]:
    """
    Получить URL для загрузки фото на стену.
    """
    try:
        url = "https://api.vk.com/method/photos.getWallUploadServer"
        params = {
            "access_token": VK_ACCESS_TOKEN,
            "v": VK_API_VERSION,
            "group_id": abs(int(VK_OWNER_ID)),  # Для группы используем положительное значение
        }
        
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        if "error" in data:
            print(f"VK API error: {data['error']}")
            return None
        
        return data.get("response", {}).get("upload_url")
    
    except Exception as e:
        print(f"Ошибка получения upload server: {e}")
        return None


def upload_photo_to_server(upload_url: str, image_path: str) -> Optional[dict]:
    """
    Загрузить фото на сервер VK.
    """
    try:
        path = Path(image_path)
        if not path.exists():
            print(f"Файл не найден: {image_path}")
            return None
        
        with open(path, "rb") as f:
            response = requests.post(
                upload_url,
                files={"photo": f},
                timeout=60
            )
        
        response.raise_for_status()
        return response.json()
    
    except Exception as e:
        print(f"Ошибка загрузки фото на сервер VK: {e}")
        return None


def save_wall_photo(upload_result: dict) -> Optional[str]:
    """
    Сохранить загруженное фото.
    Возвращает attachment string вида "photo123_456".
    """
    try:
        url = "https://api.vk.com/method/photos.saveWallPhoto"
        params = {
            "access_token": VK_ACCESS_TOKEN,
            "v": VK_API_VERSION,
            "group_id": abs(int(VK_OWNER_ID)),
            "photo": upload_result.get("photo"),
            "server": upload_result.get("server"),
            "hash": upload_result.get("hash"),
        }
        
        response = requests.post(url, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        if "error" in data:
            print(f"VK API error: {data['error']}")
            return None
        
        photos = data.get("response", [])
        if photos:
            photo = photos[0]
            return f"photo{photo['owner_id']}_{photo['id']}"
        
        return None
    
    except Exception as e:
        print(f"Ошибка сохранения фото VK: {e}")
        return None


def wall_post(message: str, attachments: Optional[str] = None) -> VKResult:
    """
    Опубликовать пост на стене.
    """
    try:
        url = "https://api.vk.com/method/wall.post"
        params = {
            "access_token": VK_ACCESS_TOKEN,
            "v": VK_API_VERSION,
            "owner_id": VK_OWNER_ID,
            "message": message,
            "from_group": 1,  # От имени группы
        }
        
        if attachments:
            params["attachments"] = attachments
        
        response = requests.post(url, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        if "error" in data:
            return VKResult(
                success=False,
                error=f"{data['error'].get('error_code')}: {data['error'].get('error_msg')}"
            )
        
        post_id = data.get("response", {}).get("post_id")
        return VKResult(success=True, post_id=str(post_id) if post_id else None)
    
    except Exception as e:
        return VKResult(success=False, error=str(e))


def publish_vk(text: str, image_path: Optional[str]) -> VKResult:
    """
    Полный цикл публикации в VK:
    1. Получить upload server
    2. Загрузить фото
    3. Сохранить фото
    4. Опубликовать пост
    """
    attachment = None
    
    if image_path and Path(image_path).exists():
        # Получаем URL для загрузки
        upload_url = get_wall_upload_server()
        if upload_url:
            # Загружаем фото
            upload_result = upload_photo_to_server(upload_url, image_path)
            if upload_result:
                # Сохраняем фото
                attachment = save_wall_photo(upload_result)
    
    # Публикуем пост
    return wall_post(text, attachment)
