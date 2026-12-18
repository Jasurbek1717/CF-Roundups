# -*- coding: utf-8 -*-
"""
cf_project.py — сохранение и загрузка подборок файлом проекта (JSON).

Подборки живут только в открытой вкладке браузера: обновление страницы, перезапуск или
«засыпание» приложения на Streamlit Cloud их стирает. Файл проекта позволяет сохранить
работу на компьютер и продолжить позже. Загружаются также CSV, выгруженные для блога.

Формат файла:
  {"format": "cf-roundups-project", "version": 1, "saved_at": "...",
   "roundups": [{"title", "category", "intro", "cta",
                 "items": [{"id", "title", "description", "image", "url", "cta"}]}]}
"""
from __future__ import annotations

import csv
import datetime as dt
import json
from typing import List

import cf_export as ex

FORMAT = "cf-roundups-project"
VERSION = 1
MAX_BYTES = 5 * 1024 * 1024        # защита от случайно выбранного огромного файла
MAX_ROUNDUPS = 500
MAX_ITEMS = 2000
MAX_TEXT = 20_000

ROUNDUP_FIELDS = ("title", "category", "intro", "cta")
ITEM_FIELDS = ("id", "title", "description", "image", "url", "cta")


def dump(roundups: List[dict]) -> bytes:
    """Подборки из st.session_state -> байты файла проекта."""
    doc = {
        "format": FORMAT,
        "version": VERSION,
        "saved_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "roundups": [
            {**{k: str(r.get(k) or "") for k in ROUNDUP_FIELDS},
             "items": [{k: str(it.get(k) or "") for k in ITEM_FIELDS} for it in r.get("items", [])]}
            for r in roundups
        ],
    }
    return json.dumps(doc, ensure_ascii=False, indent=1).encode("utf-8")


def _text(value, where: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        raise ValueError(f"{where}: ожидается текст.")
    s = str(value)
    if len(s) > MAX_TEXT:
        raise ValueError(f"{where}: слишком длинный текст ({len(s)} символов).")
    return s


def load(data: bytes) -> List[dict]:
    """Байты файла проекта -> подборки (без служебных rid/ver). ValueError при ошибке формата."""
    if len(data) > MAX_BYTES:
        raise ValueError("Файл слишком большой для файла проекта.")
    try:
        doc = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError("Это не файл проекта CF Roundups (не удалось прочитать JSON).") from e
    if not isinstance(doc, dict) or doc.get("format") != FORMAT:
        raise ValueError("Это не файл проекта CF Roundups.")
    if doc.get("version") != VERSION:
        raise ValueError(f"Версия файла проекта {doc.get('version')!r} не поддерживается.")
    raw = doc.get("roundups")
    if not isinstance(raw, list) or len(raw) > MAX_ROUNDUPS:
        raise ValueError("В файле проекта нет списка подборок или их слишком много.")
    out = []
    for n, r in enumerate(raw, 1):
        if not isinstance(r, dict) or not isinstance(r.get("items", []), list):
            raise ValueError(f"Подборка {n}: неверная структура.")
        if len(r.get("items", [])) > MAX_ITEMS:
            raise ValueError(f"Подборка {n}: слишком много товаров.")
        rt = {k: _text(r.get(k), f"Подборка {n}, поле {k}") for k in ROUNDUP_FIELDS}
        items = []
        for m, it in enumerate(r.get("items", []), 1):
            if not isinstance(it, dict):
                raise ValueError(f"Подборка {n}, товар {m}: неверная структура.")
            item = {k: _text(it.get(k), f"Подборка {n}, товар {m}, поле {k}") for k in ITEM_FIELDS}
            item["id"] = item["id"] or item["url"] or f"import-{n}-{m}"
            items.append(item)
        rt["items"] = items
        out.append(rt)
    return out


def from_csv(data: bytes) -> List[dict]:
    """CSV в формате шаблона -> подборки. ID товара = ссылка (в CSV своего ID нет)."""
    if len(data) > MAX_BYTES:
        raise ValueError("Файл слишком большой.")
    try:
        parsed = ex.from_csv_bytes(data)
    except UnicodeDecodeError as e:
        raise ValueError("CSV должен быть в кодировке UTF-8.") from e
    except csv.Error as e:
        raise ValueError(f"Не удалось разобрать CSV: {e}.") from e
    out = []
    for n, r in enumerate(parsed, 1):
        items = [{"id": it.affiliate_url or f"csv-{n}-{m}", "title": it.title, "description": it.description,
                  "image": it.image_url, "url": it.affiliate_url, "cta": it.cta}
                 for m, it in enumerate(r.items, 1)]
        out.append({"title": r.title, "category": r.category, "intro": r.intro, "cta": r.cta, "items": items})
    return out
