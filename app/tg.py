"""
Публикация в Telegram через Bot API.
"""
from dataclasses import dataclass
from typing import Optional
from pathlib import Path

import requests

from .config import TG_BOT_TOKEN, TG_CHAT_ID


@dataclass
class TGResult:
    """Результат публикации в Telegram."""
    success: bool
    message_id: Optional[int] = None
    error: Optional[str] = None


def send_photo(
    image_path: str,
    caption: str
) -> TGResult:
    """
    Отправить фото с подписью в Telegram.
    """
    try:
        url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendPhoto"
        
        path = Path(image_path)
        if not path.exists():
            return TGResult(success=False, error=f"Файл не найден: {image_path}")
        
        # Обрезаем caption если слишком длинный (лимит 1024 символа)
        if len(caption) > 1024:
            caption = caption[:1020] + "..."
        
        with open(path, "rb") as f:
            response = requests.post(
                url,
                data={
                    "chat_id": TG_CHAT_ID,
                    "caption": caption,
                    "parse_mode": "HTML",
                },
                files={"photo": f},
                timeout=60
            )
        
        response.raise_for_status()
        data = response.json()
        
        if data.get("ok"):
            message_id = data.get("result", {}).get("message_id")
            return TGResult(success=True, message_id=message_id)
        else:
            return TGResult(success=False, error=data.get("description", "Unknown error"))
    
    except Exception as e:
        return TGResult(success=False, error=str(e))


def send_message(text: str) -> TGResult:
    """
    Отправить текстовое сообщение (без фото).
    """
    try:
        url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage"
        
        # Обрезаем текст если слишком длинный (лимит 4096 символов)
        if len(text) > 4096:
            text = text[:4092] + "..."
        
        response = requests.post(
            url,
            json={
                "chat_id": TG_CHAT_ID,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
            },
            timeout=30
        )
        
        response.raise_for_status()
        data = response.json()
        
        if data.get("ok"):
            message_id = data.get("result", {}).get("message_id")
            return TGResult(success=True, message_id=message_id)
        else:
            return TGResult(success=False, error=data.get("description", "Unknown error"))
    
    except Exception as e:
        return TGResult(success=False, error=str(e))


def publish_tg(caption: str, image_path: Optional[str]) -> TGResult:
    """
    Публикация в Telegram.
    Если есть изображение — sendPhoto, иначе — sendMessage.
    """
    if image_path and Path(image_path).exists():
        return send_photo(image_path, caption)
    else:
        return send_message(caption)
