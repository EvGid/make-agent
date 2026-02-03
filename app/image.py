import hashlib
import requests
import re
from datetime import datetime
from pathlib import Path
from typing import Optional
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from .config import MEDIA_DIR, DEFAULT_IMAGE_PATH, USER_AGENT


def get_image_path() -> Path:
    """Получить путь для сохранения изображения (YYYY/MM/DD/)."""
    now = datetime.now()
    path = MEDIA_DIR / now.strftime("%Y/%m/%d")
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_filename_from_url(url: str) -> str:
    """Извлечь имя файла из URL."""
    parsed = urlparse(url)
    path = parsed.path
    
    # Извлекаем имя файла
    filename = path.split("/")[-1] if "/" in path else path
    
    # Если имя слишком длинное или пустое, генерируем хэшь
    if not filename or len(filename) > 100 or "?" in filename:
        ext = ".jpg"
        # Пытаемся определить расширение
        for e in [".jpg", ".jpeg", ".png", ".gif", ".webp"]:
            if e in path.lower():
                ext = e
                break
        filename = hashlib.md5(url.encode()).hexdigest()[:16] + ext
    
    return filename


def download_image(url: str) -> Optional[str]:
    """
    Скачать изображение и вернуть путь к файлу.
    Возвращает None, если не удалось скачать.
    """
    try:
        headers = {"User-Agent": USER_AGENT}
        response = requests.get(url, headers=headers, timeout=30, stream=True)
        response.raise_for_status()
        
        # Проверяем тип контента
        content_type = response.headers.get("Content-Type", "")
        if not content_type.startswith("image/"):
            return None
        
        # Проверяем размер (минимум 10KB)
        content_length = response.headers.get("Content-Length")
        if content_length and int(content_length) < 10000:
            return None
        
        # Определяем путь для сохранения
        save_dir = get_image_path()
        filename = get_filename_from_url(url)
        filepath = save_dir / filename
        
        # Сохраняем файл
        with open(filepath, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        # Проверка размера скачанного файла
        if filepath.stat().st_size < 10000:
            filepath.unlink()
            return None

        return str(filepath)
    
    except Exception as e:
        print(f"Ошибка загрузки изображения {url}: {e}")
        return None


def extract_best_image_url(html: str, base_url: str) -> Optional[str]:
    """
    Парсит HTML и возвращает лучший URL картинки.
    """
    soup = BeautifulSoup(html, "html.parser")
    candidates = []

    # 1. Собираем всех кандидатов
    # а) img src
    for img in soup.find_all("img"):
        src = img.get("src") or img.get("data-src")
        if src:
            candidates.append({"url": src, "priority": 1})
        
        # б) img srcset
        srcset = img.get("srcset") or img.get("data-srcset")
        if srcset:
            parts = srcset.split(",")
            # Берем самый большой по дескриптору w
            best_part = ""
            max_w = 0
            for p in parts:
                p = p.strip()
                if not p: continue
                match = re.search(r"\s(\d+)w$", p)
                if match:
                    w = int(match.group(1))
                    if w > max_w:
                        max_w = w
                        best_part = p.split()[0]
            if best_part:
                candidates.append({"url": best_part, "priority": 2})

    # в) source srcset
    for source in soup.find_all("source"):
        srcset = source.get("srcset")
        if srcset:
            parts = srcset.split(",")
            best_part = parts[-1].strip().split()[0] # Обычно последний самый большой
            candidates.append({"url": best_part, "priority": 2})

    if not candidates:
        return None

    # 2. Фильтрация и нормализация
    valid_candidates = []
    trash_keywords = ["svg", "ico", "data:", "blank", "sprite", "logo", "avatar", "icon", "pixel", "tracking"]
    
    for c in candidates:
        url = c["url"]
        url_lower = url.lower()
        
        if any(tk in url_lower for tk in trash_keywords):
            continue
            
        full_url = urljoin(base_url, url)
        c["url"] = full_url
        
        # Эвристика по ключевым словам в пути
        priority = c["priority"]
        good_keywords = ["hero", "cover", "article", "content", "news", "main"]
        if any(gk in url_lower for gk in good_keywords):
            priority += 5
            
        c["score"] = priority
        valid_candidates.append(c)

    if not valid_candidates:
        return None

    # Сортируем по весу
    valid_candidates.sort(key=lambda x: x["score"], reverse=True)
    return valid_candidates[0]["url"]


def generate_brand_cover(title: str, out_path: Path) -> str:
    """
    Генерирует брендированную картинку заглушку.
    """
    width, height = 1200, 630
    # Градиентный фон (эмуляция: заполняем цветом)
    image = Image.new("RGB", (width, height), color=(20, 24, 33)) # Темно-синий/черный
    draw = ImageDraw.Draw(image)

    # Используем DejaVuSans если есть
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    try:
        font_main = ImageFont.truetype(font_path, 60)
        font_header = ImageFont.truetype(font_path, 32)
        font_footer = ImageFont.truetype(font_path, 28)
    except:
        font_main = ImageFont.load_default()
        font_header = ImageFont.load_default()
        font_footer = ImageFont.load_default()

    # Сверху: Новости туризма
    draw.text((60, 40), "НОВОСТИ ТУРИЗМА", font=font_header, fill=(200, 200, 200))
    
    # Дата
    date_str = datetime.now().strftime("%d.%m.%Y")
    draw.text((60, 85), date_str, font=font_footer, fill=(150, 150, 150))

    # Заголовок (обрезаем и переносим)
    max_len = 110
    if len(title) > max_len:
        title = title[:max_len-3] + "..."
    
    # Простой перенос строк (по 30-40 символов)
    import textwrap
    lines = textwrap.wrap(title, width=35)
    y_text = 200
    for line in lines[:4]: # Не больше 4 строк
        draw.text((60, y_text), line, font=font_main, fill=(255, 255, 255))
        y_text += 70

    # Снизу: 04travel.ru
    draw.text((width - 250, height - 70), "04travel.ru", font=font_footer, fill=(0, 150, 255)) # Акцентный синий

    image.save(out_path, "JPEG", quality=85, optimize=True)
    return str(out_path)


def ensure_image(image_url: Optional[str], html: Optional[str] = None, page_url: Optional[str] = None, title: Optional[str] = None) -> tuple[str, Optional[str]]:
    """
    Улучшенная логика получения изображения.
    """
    # 1. Если есть image_url (og:image), пробуем его
    if image_url:
        print(f"image: using og:image {image_url}")
        path = download_image(image_url)
        if path:
            return path, image_url

    # 2. Если не вышло или нет og:image, пробуем вытащить из HTML
    if html and page_url:
        best_url = extract_best_image_url(html, page_url)
        if best_url:
            print(f"image: selected from <img>: {best_url}")
            path = download_image(best_url)
            if path:
                return path, best_url
    
    # 3. Если ничего не нашли - генерируем обложку
    save_dir = get_image_path()
    h = hashlib.md5((title or "default").encode()).hexdigest()[:10]
    gen_filename = f"generated-{h}.jpg"
    gen_path = save_dir / gen_filename
    
    if not gen_path.exists():
        generate_brand_cover(title or "Новости Алтая", gen_path)
        print(f"image: generated brand cover: {gen_path}")
    else:
        print(f"image: using existing brand cover: {gen_path}")

    return str(gen_path), None


def convert_to_jpg(image_path: str) -> str:
    """
    Конвертировать изображение в JPG если нужно.
    Опционально, требует pillow.
    """
    try:
        from PIL import Image
        
        path = Path(image_path)
        if path.suffix.lower() in [".jpg", ".jpeg"]:
            return image_path
        
        # Конвертируем
        with Image.open(image_path) as img:
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            
            new_path = path.with_suffix(".jpg")
            img.save(new_path, "JPEG", quality=85, optimize=True)
            return str(new_path)
    
    except ImportError:
        # pillow не установлен, возвращаем как есть
        return image_path
    except Exception as e:
        print(f"Ошибка конвертации изображения: {e}")
        return image_path
