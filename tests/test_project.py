"""Сохранение и загрузка подборок: файл проекта (JSON) и обратный импорт CSV."""
import json, os
import pytest
import cf_export as ex
import cf_project as cp

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "roundups-template.csv")
RAW = open(FIX, "rb").read()

def session_roundups():
    return [{"rid": 7, "ver": 3, "title": "Best Fonts", "category": "Fonts", "intro": "Intro, with comma",
             "cta": "View", "items": [
                 {"id": "p1", "title": "Font «один»", "description": "d1", "image": "https://i/1.jpg",
                  "url": "https://www.creativefabrica.com/product/a/", "cta": ""},
                 {"id": "p2", "title": "=cmd", "description": "", "image": "https://i/2.jpg",
                  "url": "https://www.creativefabrica.com/product/b/", "cta": "Get it"}]}]

# --- CSV: обратный импорт ----------------------------------------------------
def test_csv_import_reexports_template_byte_for_byte():
    assert ex.to_csv_bytes(ex.from_csv_bytes(RAW)) == RAW

def test_csv_import_accepts_semicolon_and_bom():
    rts = ex.from_csv_bytes(RAW)
    data = ex.to_csv_bytes(rts, delimiter=";", bom=True)
    back = ex.from_csv_bytes(data)
    assert [r.title for r in back] == [r.title for r in rts]
    assert [len(r.items) for r in back] == [3, 2]

def test_csv_import_rejects_foreign_header():
    with pytest.raises(ValueError):
        ex.from_csv_bytes(b"name,url\nx,y\n")
    with pytest.raises(ValueError):
        cp.from_csv("Ошибка".encode("cp1251"))

def test_csv_to_session_roundups():
    rts = cp.from_csv(RAW)
    assert len(rts) == 2 and rts[0]["category"] == "Fonts" and rts[0]["cta"] == "View on Creative Fabrica"
    assert rts[1]["items"][1]["cta"] == "Get this file"
    assert all(it["id"] == it["url"] for r in rts for it in r["items"])

# --- файл проекта ----------------------------------------------------------------
def test_project_roundtrip_keeps_everything_but_service_fields():
    src = session_roundups()
    back = cp.load(cp.dump(src))
    assert len(back) == 1 and "rid" not in back[0] and "ver" not in back[0]
    for k in ("title", "category", "intro", "cta"):
        assert back[0][k] == src[0][k]
    assert back[0]["items"] == src[0]["items"]

@pytest.mark.parametrize("payload", [
    b"not json",
    json.dumps({"format": "other", "version": 1, "roundups": []}).encode(),
    json.dumps({"format": cp.FORMAT, "version": 99, "roundups": []}).encode(),
    json.dumps({"format": cp.FORMAT, "version": 1, "roundups": "x"}).encode(),
    json.dumps({"format": cp.FORMAT, "version": 1, "roundups": [{"title": {"x": 1}, "items": []}]}).encode(),
    json.dumps({"format": cp.FORMAT, "version": 1, "roundups": [{"title": "t", "items": ["x"]}]}).encode(),
])
def test_project_load_rejects_bad_files(payload):
    with pytest.raises(ValueError):
        cp.load(payload)

def test_project_load_rejects_oversized(monkeypatch):
    monkeypatch.setattr(cp, "MAX_BYTES", 10)
    with pytest.raises(ValueError):
        cp.load(cp.dump(session_roundups()))

# --- защита экспорта ----------------------------------------------------------------
def to_export(rts):
    return [ex.Roundup(r["title"], r["category"], r["intro"], r["cta"],
                       [ex.Item(i["title"], i["description"], i["image"], i["url"], i["cta"]) for i in r["items"]])
            for r in rts]

def test_excel_safe_neutralizes_formulas_and_import_restores_them():
    rts = to_export(session_roundups())
    plain = ex.to_csv_bytes(rts).decode()
    safe = ex.to_csv_bytes(rts, excel_safe=True).decode()
    assert ",=cmd," in plain and ",'=cmd," in safe
    assert ex.from_csv_bytes(safe.encode())[0].items[1].title == "=cmd"

def test_validation_warns_about_formula_like_values():
    _, warns = ex.validate(to_export(session_roundups()))
    assert any("формулу" in w for w in warns)

def test_cf_domain_check_requires_real_subdomain():
    assert ex.is_http_url("https://www.creativefabrica.com/p/", "creativefabrica.com")
    assert ex.is_http_url("https://creativefabrica.com/p/", "creativefabrica.com")
    assert not ex.is_http_url("https://evilcreativefabrica.com/p/", "creativefabrica.com")
    assert not ex.is_http_url("https://creativefabrica.com.evil.io/p/", "creativefabrica.com")
