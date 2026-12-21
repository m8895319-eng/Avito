# -*- coding: utf-8 -*-
"""Опциональные внешние AI-возможности через OpenAI-совместимый API.
Числовая логика остаётся локальной и проверяемой. Вызовы выполняются только
при настройке API-ключа; для vision нужен отдельный явный переключатель."""
import httpx
import os
import base64
from pathlib import Path


def ensure_vapid_keys(data_dir: str) -> dict:
    """Создаёт локальную пару VAPID при первом запуске и возвращает public key.

    Приватный PEM хранится только в каталоге данных приложения с правами 0600.
    Его можно заменить переменной AVITO_VAPID_PRIVATE_KEY (путь к PEM или raw base64url).
    """
    try:
        from py_vapid import Vapid
        from cryptography.hazmat.primitives import serialization
        configured = os.environ.get("AVITO_VAPID_PRIVATE_KEY", "").strip()
        if configured:
            vapid = Vapid.from_file(configured) if os.path.isfile(configured) else Vapid.from_string(configured)
            private_value = configured
        else:
            key_path = Path(data_dir) / "vapid_private.pem"
            if key_path.exists():
                vapid = Vapid.from_file(str(key_path))
            else:
                vapid = Vapid()
                vapid.generate_keys()
                vapid.save_key(str(key_path))
                try:
                    os.chmod(key_path, 0o600)
                except OSError:
                    pass
            private_value = str(key_path)
            os.environ["AVITO_VAPID_PRIVATE_KEY"] = private_value
        pub = vapid.public_key.public_bytes(
            serialization.Encoding.X962,
            serialization.PublicFormat.UncompressedPoint,
        )
        public_value = base64.urlsafe_b64encode(pub).decode("ascii").rstrip("=")
        os.environ["AVITO_VAPID_PUBLIC_KEY"] = public_value
        os.environ.setdefault("AVITO_VAPID_CLAIMS_EMAIL", "mailto:admin@example.invalid")
        return {"enabled": True, "public_key": public_value}
    except Exception:
        return {"enabled": False, "public_key": ""}


def _api(settings: dict):
    return (
        (settings.get("ai_api_key") or "").strip(),
        (settings.get("ai_base_url") or "https://api.openai.com/v1").strip().rstrip("/"),
        (settings.get("ai_model") or "gpt-4o-mini").strip(),
    )


async def enhance_opinion(opinion: dict, settings: dict) -> dict:
    api_key, base_url, model = _api(settings)
    if not api_key:
        return opinion
    prompt = (
        "Ты — помощник для поиска выгодных покупок. Перепиши кратко мнение ИИ о сделке "
        "на русском, простым языком, без гарантий прибыли. Не добавляй фактов, которых нет. "
        "Данные: " + str(opinion)[:2000]
    )
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": 400},
            )
            if resp.status_code == 200:
                text = resp.json()["choices"][0]["message"]["content"].strip()
                if text:
                    opinion = dict(opinion)
                    opinion["llm_comment"] = text
    except Exception:
        pass  # недоступность внешнего API не блокирует локальный анализ
    return opinion


async def analyze_images(photo_urls: list, title: str, category: str, settings: dict) -> dict:
    """Анализирует до 3 публичных URL изображений мультимодальной моделью.

    Подлинность товара не подтверждается. URL отправляются внешнему AI-провайдеру
    только если владелец явно включил vision и настроил API-ключ.
    """
    api_key, base_url, model = _api(settings)
    if not api_key:
        return {"vision_status": "not_configured", "vision_summary": "Для CV-анализа настройте AI API-ключ.",
                "vision_defects": [], "vision_confidence": "low"}
    urls = [u for u in (photo_urls or []) if isinstance(u, str) and u.startswith(("https://", "http://"))][:3]
    if not urls:
        return {"vision_status": "no_public_images", "vision_summary": "Нет доступных публичных URL фотографий для CV-анализа.",
                "vision_defects": [], "vision_confidence": "low"}
    content = [{
        "type": "text",
        "text": (
            f"Проанализируй реальные видимые признаки на фотографиях товара. Название: {title[:300]}. "
            f"Категория: {category}. Ответь по-русски кратко: видимые повреждения/дефекты, "
            "соответствие фото названию (только если есть явные признаки), какие детали не удалось проверить, "
            "какие дополнительные фото запросить. НЕ подтверждай оригинальность/подлинность, "
            "не идентифицируй продавца, не делай выводов о мошенничестве. Если фото недостаточно — так и скажи."
        ),
    }]
    content.extend({"type": "image_url", "image_url": {"url": u, "detail": "low"}} for u in urls)
    try:
        async with httpx.AsyncClient(timeout=45) as client:
            resp = await client.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": model, "messages": [{"role": "user", "content": content}], "max_tokens": 500},
            )
            if resp.status_code != 200:
                return {"vision_status": "unavailable", "vision_summary": f"CV-провайдер ответил кодом {resp.status_code}; локальный чек-лист доступен.",
                        "vision_defects": [], "vision_confidence": "low"}
            text = resp.json()["choices"][0]["message"]["content"].strip()
            return {
                "vision_status": "analyzed",
                "vision_summary": text,
                "vision_defects": [],
                "vision_confidence": "предварительная",
                "vision_provider_model": model,
                "vision_images_sent": len(urls),
                "vision_disclaimer": "Автоматический анализ фото может ошибаться. Подлинность и исправность проверяйте лично.",
            }
    except Exception as exc:
        return {"vision_status": "unavailable", "vision_summary": f"CV-анализ недоступен: {type(exc).__name__}. Используйте чек-лист проверки.",
                "vision_defects": [], "vision_confidence": "low"}


async def send_telegram(bot_token: str, chat_id: str, text: str) -> bool:
    if not bot_token or not chat_id:
        return False
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                f"https://api.telegram.org/bot{bot_token}/sendMessage",
                json={"chat_id": chat_id, "text": text[:4000]},
            )
            return resp.status_code == 200
    except Exception:
        return False


async def send_web_push(subscription: dict, payload: str, settings: dict) -> bool:
    """Опциональный Web Push (Android/PWA) с VAPID env vars."""
    try:
        from pywebpush import webpush
        import asyncio
        private_key = settings.get("vapid_private_key") or os.environ.get("AVITO_VAPID_PRIVATE_KEY")
        claims_email = settings.get("vapid_claims_email") or os.environ.get("AVITO_VAPID_CLAIMS_EMAIL", "mailto:admin@example.invalid")
        if not private_key:
            return False
        await asyncio.to_thread(
            webpush,
            subscription_info=subscription,
            data=payload,
            vapid_private_key=private_key,
            vapid_claims={"sub": claims_email},
            ttl=60 * 60,
            timeout=10,
        )
        return True
    except Exception:
        return False
