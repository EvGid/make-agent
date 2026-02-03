"""
News Agent - FastAPI приложение для публикации новостей.
"""
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel

from .db import is_duplicate, save_item, update_item, NewsItem
from .config import INTAKE_SECRET
from .extract import extract_content
from .image import ensure_image
from .wp import publish_wp
from .tg import publish_tg
from .vk import publish_vk
from .max import publish_max

app = FastAPI(
    title="News Agent",
    description="HTTP-сервис для публикации новостей в VK, Telegram и WordPress",
    version="1.0.0"
)


class IngestRequest(BaseModel):
    """Входящий запрос от Make."""
    title: str
    url: str
    source: str = "unknown"
    published_at: Optional[str] = None
    text: str = ""
    html: str = ""


class IngestResponse(BaseModel):
    """Ответ на /ingest."""
    status: str  # ok, skipped, error
    reason: Optional[str] = None
    final_url: Optional[str] = None
    image_url: Optional[str] = None
    wp_post_id: Optional[int] = None
    vk_post_id: Optional[str] = None
    tg_message_id: Optional[int] = None


class HealthResponse(BaseModel):
    """Ответ на /health."""
    ok: bool


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Проверка здоровья сервиса."""
    return HealthResponse(ok=True)


@app.post("/ingest", response_model=IngestResponse)
async def ingest(request: IngestRequest, x_intake_secret: Optional[str] = Header(None)):
    if x_intake_secret != INTAKE_SECRET:
        raise HTTPException(status_code=401, detail="Invalid secret")
    """
    Основной эндпоинт для приёма новостей.
    
    Логика:
    1. Извлечь контент и развернуть URL
    2. Проверить дедуп
    3. Скачать картинку
    4. Опубликовать в WordPress, Telegram, VK
    5. Сохранить результат в БД
    """
    try:
        # 1. Извлекаем контент
        content = extract_content(
            url=request.url,
            title=request.title,
            text=request.text,
            html=request.html
        )
        
        # 2. Проверяем дедуп
        if is_duplicate(request.url, content.final_url):
            return IngestResponse(
                status="skipped",
                reason="Дубликат: новость уже была опубликована",
                final_url=content.final_url
            )
        
        # 3. Получаем картинку
        image_path, image_url = ensure_image(
            content.image_url, 
            html=content.raw_html, 
            page_url=content.final_url, 
            title=content.title
        )
        
        # Создаём запись в БД
        item = NewsItem(
            url=request.url,
            final_url=content.final_url,
            created_at=datetime.now().isoformat(),
            status="processing",
            image_url=image_url,
            image_path=image_path
        )
        item_id = save_item(item)
        
        errors = []
        
        # 4. Публикуем в WordPress
        wp_result = publish_wp(
            title=content.title,
            html_content=content.html_content,
            excerpt=content.excerpt,
            image_path=image_path
        )
        
        wp_post_id = None
        if wp_result.success:
            wp_post_id = wp_result.post_id
            update_item(item_id, wp_post_id=wp_post_id)
        else:
            errors.append(f"WordPress: {wp_result.error}")
        
        # 5. Публикуем в Telegram
        tg_result = publish_tg(
            caption=content.tg_caption,
            image_path=image_path
        )
        
        tg_message_id = None
        if tg_result.success:
            tg_message_id = tg_result.message_id
            update_item(item_id, tg_message_id=tg_message_id)
        else:
            errors.append(f"Telegram: {tg_result.error}")
        
        # 6. Публикуем в VK
        vk_result = publish_vk(
            text=content.full_post_text,
            image_path=image_path
        )
        
        vk_post_id = None
        if vk_result.success:
            vk_post_id = vk_result.post_id
            update_item(item_id, vk_post_id=vk_post_id)
        else:
            errors.append(f"VK: {vk_result.error}")
        
        # 7. MAX (заглушка)
        max_result = publish_max(
            text=content.full_post_text,
            image_path=image_path
        )
        
        if not max_result.success and not max_result.skipped:
            errors.append(f"MAX: {max_result.error}")
        
        # Обновляем статус
        if errors:
            error_text = "; ".join(errors)
            update_item(item_id, status="partial", error=error_text)
            
            # Если все платформы упали — это ошибка
            if not wp_post_id and not tg_message_id and not vk_post_id:
                return IngestResponse(
                    status="error",
                    reason=error_text,
                    final_url=content.final_url,
                    image_url=image_url
                )
        else:
            update_item(item_id, status="published")
        
        return IngestResponse(
            status="ok",
            final_url=content.final_url,
            image_url=image_url,
            wp_post_id=wp_post_id,
            vk_post_id=vk_post_id,
            tg_message_id=tg_message_id
        )
    
    except Exception as e:
        return IngestResponse(
            status="error",
            reason=str(e)
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8099)
