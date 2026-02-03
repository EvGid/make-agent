"""
Извлечение контента из новостей и формирование постов.
"""
import re
import string
from urllib.parse import urlparse, parse_qs, urljoin
from typing import Optional
from dataclasses import dataclass

import requests
from bs4 import BeautifulSoup

from .config import (
    USER_AGENT,
    ALTAI_GEO_WORDS,
    PRIORITY_KEYWORDS,
    BASE_HASHTAGS,
    MIN_HTML_LENGTH,
    CONTENT_MIN_LENGTH,
    CONTENT_MAX_LENGTH,
    BULLET_MIN_LENGTH,
    BULLET_MAX_LENGTH,
    BULLETS_COUNT,
    CTA_TEXT,
)


@dataclass
class ExtractedContent:
    """Извлечённый контент статьи."""
    final_url: str
    title: str
    text: str
    bullets: list[str]
    excerpt: str
    html_content: str
    image_url: Optional[str]
    raw_html: str  # Добавлено: исходный HTML для поиска картинок
    hashtags: list[str]
    full_post_text: str
    tg_caption: str


def resolve_google_url(url: str) -> str:
    """
    Развернуть Google Alerts URL.
    Если URL содержит google.com/url?, извлекаем параметр 'url'.
    """
    parsed = urlparse(url)
    
    if "google.com" in parsed.netloc and "/url" in parsed.path:
        query_params = parse_qs(parsed.query)
        if "url" in query_params:
            return query_params["url"][0]
    
    return url


def resolve_redirects(url: str) -> str:
    """
    Развернуть все редиректы и получить финальный URL.
    """
    # Сначала обрабатываем Google URL
    url = resolve_google_url(url)
    
    try:
        headers = {"User-Agent": USER_AGENT}
        response = requests.get(url, headers=headers, allow_redirects=True, timeout=20)
        return response.url
    except Exception:
        return url


def fetch_html(url: str) -> str:
    """Скачать HTML страницы."""
    headers = {"User-Agent": USER_AGENT}
    try:
        response = requests.get(url, headers=headers, timeout=20)
        response.raise_for_status()
        return response.text
    except Exception as e:
        raise ValueError(f"Не удалось скачать страницу: {e}")


def extract_og_image(soup: BeautifulSoup) -> Optional[str]:
    """Извлечь изображение из meta-тегов."""
    # og:image
    og_image = soup.find("meta", property="og:image")
    if og_image and og_image.get("content"):
        return og_image["content"]
    
    # twitter:image
    twitter_image = soup.find("meta", attrs={"name": "twitter:image"})
    if twitter_image and twitter_image.get("content"):
        return twitter_image["content"]
    
    return None


def extract_first_image(soup: BeautifulSoup, base_url: str) -> Optional[str]:
    """Извлечь первую подходящую картинку из статьи."""
    # Ищем картинки в контенте
    for img in soup.find_all("img"):
        src = img.get("src") or img.get("data-src")
        if not src:
            continue
        
        # Пропускаем иконки и маленькие изображения
        width = img.get("width")
        height = img.get("height")
        
        if width and width.isdigit() and int(width) < 200:
            continue
        if height and height.isdigit() and int(height) < 200:
            continue
        
        # Пропускаем служебные изображения
        src_lower = src.lower()
        skip_patterns = [
            "logo", "icon", "avatar", "sprite", "pixel", "tracking",
            "badge", "button", "social", "share", "ad", "banner"
        ]
        if any(p in src_lower for p in skip_patterns):
            continue
        
        # Приводим к абсолютному URL
        return urljoin(base_url, src)
    
    return None


def extract_text_content(soup: BeautifulSoup) -> str:
    """Извлечь основной текст статьи."""
    # Удаляем ненужные элементы
    for tag in soup.find_all(["script", "style", "nav", "header", "footer", "aside", "form"]):
        tag.decompose()
    
    # Ищем основной контент
    content_selectors = [
        "article",
        '[class*="content"]',
        '[class*="article"]',
        '[class*="post"]',
        "main",
        ".entry-content",
        ".post-content",
        "#content",
    ]
    
    content = None
    for selector in content_selectors:
        content = soup.select_one(selector)
        if content:
            break
    
    if not content:
        content = soup.body or soup
    
    # Извлекаем текст из параграфов
    paragraphs = content.find_all("p")
    text_parts = []
    
    for p in paragraphs:
        text = p.get_text(strip=True)
        if len(text) > 50:  # Пропускаем слишком короткие параграфы
            text_parts.append(text)
    
    return " ".join(text_parts)


def extract_sentences(text: str) -> list[str]:
    """Разбить текст на предложения."""
    # Простое разбиение по точкам с учётом сокращений
    sentences = re.split(r'(?<=[.!?])\s+', text)
    return [s.strip() for s in sentences if s.strip()]


def score_sentence(sentence: str) -> float:
    """
    Оценить предложение по эвристике.
    Чем выше оценка, тем лучше предложение для буллета.
    """
    score = 0.0
    sentence_lower = sentence.lower()
    
    # Длина в диапазоне 80-220 символов
    length = len(sentence)
    if BULLET_MIN_LENGTH <= length <= BULLET_MAX_LENGTH:
        score += 10
    elif length < BULLET_MIN_LENGTH * 0.5 or length > BULLET_MAX_LENGTH * 1.5:
        score -= 20  # Слишком короткие или длинные — штраф
    
    # Наличие цифр (статистика, даты)
    if re.search(r'\d+', sentence):
        score += 5
    
    # Ключевые слова
    for keyword in PRIORITY_KEYWORDS:
        if keyword in sentence_lower:
            score += 3
    
    # Гео-слова Алтая
    for geo in ALTAI_GEO_WORDS:
        if geo in sentence_lower:
            score += 4
    
    # Начинается с заглавной буквы
    if sentence[0].isupper():
        score += 1
    
    # Заканчивается точкой
    if sentence.endswith("."):
        score += 1
    
    return score


def select_bullets(sentences: list[str], count: int = BULLETS_COUNT) -> list[str]:
    """Выбрать лучшие предложения для буллетов."""
    # Оцениваем каждое предложение
    scored = [(s, score_sentence(s)) for s in sentences]
    
    # Сортируем по оценке
    scored.sort(key=lambda x: x[1], reverse=True)
    
    # Берём топ предложений
    selected = []
    for sentence, score in scored:
        if score < 0:
            continue
        
        # Обрезаем слишком длинные
        if len(sentence) > BULLET_MAX_LENGTH:
            sentence = sentence[:BULLET_MAX_LENGTH-3] + "..."
        
        selected.append(sentence)
        if len(selected) >= count:
            break
    
    return selected


def generate_hashtags(title: str) -> list[str]:
    """Сгенерировать хэштеги из заголовка."""
    hashtags = BASE_HASHTAGS.copy()
    
    # Извлекаем слова из заголовка
    words = re.findall(r'[а-яА-ЯёЁa-zA-Z]+', title)
    
    # Фильтруем и добавляем хэштеги
    stop_words = {
        "и", "в", "на", "по", "с", "к", "о", "за", "для", "от", "до",
        "что", "как", "это", "не", "из", "но", "или", "при", "так",
        "уже", "еще", "все", "его", "её", "их", "он", "она", "они",
        "the", "a", "an", "and", "or", "in", "on", "at", "to", "for"
    }
    
    added = 0
    for word in words:
        word_lower = word.lower()
        if word_lower in stop_words:
            continue
        if len(word) < 4:
            continue
        
        # Капитализируем первую букву
        hashtag = f"#{word.capitalize()}"
        if hashtag not in hashtags:
            hashtags.append(hashtag)
            added += 1
        
        if added >= 4:
            break
    
    return hashtags


def format_html_content(title: str, bullets: list[str], final_url: str) -> str:
    """Сформировать HTML контент для WordPress."""
    bullets_html = "\n".join([f"<li>{b}</li>" for b in bullets])
    
    return f"""
<ul>
{bullets_html}
</ul>

<p><a href="{final_url}" target="_blank" rel="noopener">Читать полностью</a></p>

<p><strong>{CTA_TEXT}</strong></p>
""".strip()


def format_full_text(title: str, bullets: list[str], final_url: str, hashtags: list[str]) -> str:
    """Сформировать полный текст для VK."""
    bullets_text = "\n".join([f"• {b}" for b in bullets])
    hashtags_text = " ".join(hashtags)
    
    return f"""{title}

{bullets_text}

🔗 {final_url}

{CTA_TEXT}

{hashtags_text}""".strip()


def format_tg_caption(title: str, bullets: list[str], final_url: str, hashtags: list[str]) -> str:
    """Сформировать caption для Telegram (короче, чем VK)."""
    # Берём только 2-3 буллета для Telegram
    short_bullets = bullets[:3]
    bullets_text = "\n".join([f"• {b}" for b in short_bullets])
    hashtags_text = " ".join(hashtags[:5])  # Меньше хэштегов
    
    return f"""<b>{title}</b>

{bullets_text}

<a href="{final_url}">Читать полностью</a>

{hashtags_text}""".strip()


def extract_content(
    url: str,
    title: str,
    text: str = "",
    html: str = ""
) -> ExtractedContent:
    """
    Основная функция извлечения контента.
    """
    # Развёртываем URL
    final_url = resolve_redirects(url)
    
    # Если HTML короткий или отсутствует og:image, скачиваем страницу
    need_refetch = False
    
    if not html or len(html) < MIN_HTML_LENGTH:
        need_refetch = True
    else:
        soup = BeautifulSoup(html, "html.parser")
        if not extract_og_image(soup):
            need_refetch = True
    
    if need_refetch:
        html = fetch_html(final_url)
    
    soup = BeautifulSoup(html, "html.parser")
    
    # Извлекаем картинку
    image_url = extract_og_image(soup)
    if not image_url:
        image_url = extract_first_image(soup, final_url)
    
    # Приводим к абсолютному URL
    if image_url and not image_url.startswith("http"):
        image_url = urljoin(final_url, image_url)
    
    # Извлекаем текст
    if not text or len(text) < MIN_HTML_LENGTH:
        text = extract_text_content(soup)
    
    # Обрезаем текст до нужной длины
    if len(text) > CONTENT_MAX_LENGTH:
        text = text[:CONTENT_MAX_LENGTH]
        # Обрезаем по последнему пробелу
        last_space = text.rfind(" ")
        if last_space > CONTENT_MIN_LENGTH:
            text = text[:last_space]
    
    # Извлекаем предложения и выбираем буллеты
    sentences = extract_sentences(text)
    bullets = select_bullets(sentences)
    
    # Если не нашли буллеты, берём первые предложения
    if not bullets and sentences:
        bullets = sentences[:BULLETS_COUNT]
    
    # Генерируем хэштеги
    hashtags = generate_hashtags(title)
    
    # Формируем excerpt (первые 1-2 предложения)
    excerpt = " ".join(sentences[:2])[:300] if sentences else title
    
    # Формируем контент
    html_content = format_html_content(title, bullets, final_url)
    full_post_text = format_full_text(title, bullets, final_url, hashtags)
    tg_caption = format_tg_caption(title, bullets, final_url, hashtags)
    
    return ExtractedContent(
        final_url=final_url,
        title=title,
        text=text,
        bullets=bullets,
        excerpt=excerpt,
        html_content=html_content,
        image_url=image_url,
        raw_html=html,
        hashtags=hashtags,
        full_post_text=full_post_text,
        tg_caption=tg_caption
    )
