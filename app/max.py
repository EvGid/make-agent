"""
Заглушка для публикации в MAX (ВКонтакте MAX / Сферум).
По умолчанию выключено через MAX_ENABLED=false.
"""
from dataclasses import dataclass
from typing import Optional

from .config import MAX_ENABLED


@dataclass
class MAXResult:
    """Результат публикации в MAX."""
    success: bool
    message_id: Optional[str] = None
    error: Optional[str] = None
    skipped: bool = False


def publish_max(
    text: str,
    image_path: Optional[str] = None
) -> MAXResult:
    """
    Публикация в MAX.
    
    Пока это заглушка — подключим после уточнения способа отправки в MAX.
    
    Args:
        text: Текст поста
        image_path: Путь к изображению (опционально)
    
    Returns:
        MAXResult с результатом публикации
    """
    if not MAX_ENABLED:
        return MAXResult(
            success=True,
            skipped=True,
            error="MAX отключён в конфигурации (MAX_ENABLED=false)"
        )
    
    # TODO: Реализовать публикацию в MAX
    # Здесь будет код для отправки в MAX после уточнения API
    
    return MAXResult(
        success=False,
        error="Публикация в MAX ещё не реализована. Обратитесь к разработчику для интеграции."
    )
