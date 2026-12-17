"""Сбор сырого снимка NASA APOD. Код подготовлен с помощью ChatGPT."""

import csv
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

import requests

API_URL = "https://science.nasa.gov/wp-json/wp/v2/apod-basic"
START = "2025-01-01"
END = "2025-06-30"
PAGE_SIZE = 25
MAX_PAGES = 8
TIMEOUT = (10, 30)
PAUSE_SECONDS = 1
FIELDS = ("date", "title", "media_type", "permalink", "post_id")
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"


def get_json(session, params):
    """Получает одну страницу и сообщает о сбое до записи снимка."""
    try:
        response = session.get(API_URL, params=params, timeout=TIMEOUT)
        response.raise_for_status()
    except requests.exceptions.SSLError as error:
        raise RuntimeError("Не удалось проверить TLS-сертификат NASA.") from error
    except requests.exceptions.Timeout as error:
        raise RuntimeError(f"NASA не ответила вовремя, страница {params['page']}.") from error
    except requests.exceptions.HTTPError as error:
        status = error.response.status_code
        if status == 429:
            retry_after = error.response.headers.get("Retry-After", "не указан")
            raise RuntimeError(f"NASA ограничила запросы (HTTP 429). Retry-After: {retry_after}.") from error
        raise RuntimeError(f"NASA вернула HTTP {status}, страница {params['page']}.") from error
    except requests.exceptions.RequestException as error:
        raise RuntimeError(f"Ошибка соединения с NASA, страница {params['page']}: {error}") from error

    try:
        data = response.json()
    except requests.exceptions.JSONDecodeError as error:
        raise RuntimeError(f"Ответ на странице {params['page']} не является JSON.") from error
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise RuntimeError(f"Неожиданная структура ответа на странице {params['page']}.")
    return data


def collect_pages(session):
    """Собирает страницы за фиксированный период с паузой между запросами."""
    params = {
        "date_from": START[2:].replace("-", ""),
        "date_to": END[2:].replace("-", ""),
        "per_page": PAGE_SIZE,
        "_fields": ",".join(FIELDS),
    }
    records = []
    for page in range(1, MAX_PAGES + 1):
        if page > 1:
            time.sleep(PAUSE_SECONDS)
        batch = get_json(session, {**params, "page": page})
        for item in batch:
            day = item.get("date")
            if not isinstance(day, str) or not START <= day <= END:
                raise RuntimeError(f"Страница {page} содержит запись вне периода или без даты.")
        records.extend(batch)
        if len(batch) < PAGE_SIZE:
            if not records:
                raise RuntimeError("NASA вернула пустой результат за выбранный период.")
            return records, page

    raise RuntimeError("Достигнут лимит страниц, а последняя страница полная. Снимок не записан.")


def save_raw(records, output_dir):
    """Записывает пять выбранных полей в новый CSV в порядке ответа API."""
    output_dir.mkdir(parents=True, exist_ok=True)
    created = datetime.now(timezone.utc)
    stamp = created.strftime("%Y%m%dT%H%M%S_%fZ")
    output = output_dir / f"apod_2025_h1_{stamp}.csv"
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", suffix=".tmp",
            dir=output_dir, delete=False,
        ) as file:
            temporary_path = Path(file.name)
            writer = csv.DictWriter(file, fieldnames=FIELDS, extrasaction="ignore", lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
        temporary_path.replace(output)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return output, created


def main():
    with requests.Session() as session:
        session.headers.update({"Accept": "application/json", "User-Agent": "NASA-APOD-course-project/1.0"})
        records, pages = collect_pages(session)
    output, created = save_raw(records, RAW_DIR)
    print(f"Снимок: {output.relative_to(RAW_DIR.parents[1]).as_posix()}")
    print(f"Создан: {created.isoformat(timespec='microseconds')}")
    print(f"Записей: {len(records)}. Страниц: {pages}.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError) as error:
        raise SystemExit(f"Сбор остановлен: {error}") from error
