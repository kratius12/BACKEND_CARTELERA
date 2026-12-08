"""Servicios: utilidades de fechas, textos y analizadores (sin base de datos)."""
import time
from datetime import date, datetime
from types import SimpleNamespace
from unittest import mock

import pytest

from app.services import availability, preaching_reports as pr, saturday_schedule as ss, sound, talks
from app.services import mwb_scraper, pdf_parser


# ── Informes de predicación ──────────────────────────────────────────────────

def test_parse_month():
    assert pr.parse_month("2026-09") == date(2026, 9, 1)


@pytest.mark.parametrize("today,expected", [
    (date(2026, 9, 15), 2026),   # se recogen los informes de agosto: año 2026
    (date(2026, 10, 1), 2027),   # informes de septiembre: año 2027
    (date(2027, 1, 10), 2027),
    (date(2027, 8, 31), 2027),
])
def test_current_service_year(today, expected):
    assert pr.current_service_year(today) == expected


def test_service_year_bounds_and_months():
    assert pr.service_year_bounds(2027) == (date(2026, 9, 1), date(2027, 8, 1))
    months = pr.service_year_months(2027)
    assert len(months) == 12 and months[0] == date(2026, 9, 1) and months[-1] == date(2027, 8, 1)


def test_ensure_month_available():
    sy = pr.current_service_year()
    pr.ensure_month_available(date(sy - 1, 9, 1))
    with pytest.raises(Exception):
        pr.ensure_month_available(date(sy - 2, 9, 1))


def test_sort_key_ignores_accents_and_case():
    assert sorted(["Óscar", "ana", "Bruno"], key=pr._sort_key) == ["ana", "Bruno", "Óscar"]


def _student(**kw):
    base = dict(es_precursor_reg=False, es_precursor_aux_ind=False)
    base.update(kw)
    return SimpleNamespace(**base)


def test_pioneer_and_report_status():
    assert pr.pioneer_status(_student(es_precursor_reg=True)) == "regular"
    assert pr.pioneer_status(_student(es_precursor_aux_ind=True)) == "aux_ind"
    assert pr.pioneer_status(_student()) is None
    assert pr.report_status("regular", None, _student()) == "regular"
    assert pr.report_status("auxiliar", "aux_camp", _student()) == "aux_camp"
    assert pr.report_status("auxiliar", None, _student(es_precursor_aux_ind=True)) == "aux_ind"
    assert pr.report_status("auxiliar", None, _student()) == "aux_camp"
    assert pr.report_status("publicador", None, _student()) is None
    assert pr.type_from_status("regular") == "regular"
    assert pr.type_from_status("aux_camp") == "auxiliar"
    assert pr.type_from_status(None) == "publicador"


# ── Conferencias ─────────────────────────────────────────────────────────────

def test_month_bounds_and_label():
    assert talks.month_bounds("2026-12") == (date(2026, 12, 1), date(2026, 12, 31))
    assert talks.month_bounds("2028-02") == (date(2028, 2, 1), date(2028, 2, 29))
    assert talks.month_label("2026-11") == "noviembre 2026"
    for bad in ("2026-13", "26-01", "", None):
        with pytest.raises(talks.TalkError):
            talks.month_bounds(bad)


def test_clean_text():
    assert talks.clean_text("  hola   mundo ", "x") == "hola mundo"
    assert talks.clean_text("", "x", required=False) is None
    with pytest.raises(talks.TalkError):
        talks.clean_text("", "x")
    with pytest.raises(talks.TalkError):
        talks.clean_text("a" * 11, "x", max_len=10)


def test_clean_phone():
    assert talks.clean_phone(" 300 123 4567 ") == "300 123 4567"
    assert talks.clean_phone("") is None
    for bad in ("12345", "abc1234567"):
        with pytest.raises(talks.TalkError):
            talks.clean_phone(bad)


def test_clean_outline_and_song():
    assert talks.clean_outline("12", "Título") == (12, "Título")
    assert talks.clean_song("5") == 5 and talks.clean_song(None) is None and talks.clean_song(" ") is None
    for bad in ("x", 0, 10000):
        with pytest.raises(talks.TalkError):
            talks.clean_outline(bad, "T")
    for bad in ("x", 0, 1000):
        with pytest.raises(talks.TalkError):
            talks.clean_song(bad)


# ── Sábados, sonido y disponibilidad ─────────────────────────────────────────

def test_saturday_helpers():
    assert ss.is_saturday(date(2026, 12, 12))
    assert ss.upcoming_saturday(date(2026, 12, 8)) == date(2026, 12, 12)
    assert ss.upcoming_saturday(date(2026, 12, 12)) == date(2026, 12, 12)
    assert ss.upcoming_saturday(date(2026, 12, 13)) == date(2026, 12, 19)
    assert ss.label_day(date(2026, 8, 15)) == "15 DE AGOSTO"
    assert ss.require_saturday(date(2026, 12, 12)) == date(2026, 12, 12)
    with pytest.raises(ss.ScheduleError):
        ss.require_saturday(date(2026, 12, 11))


def test_sound_label_and_midweek():
    sat = date(2026, 9, 5)
    assert sound.default_midweek(sat) == date(2026, 9, 8)  # martes siguiente
    assert sound.label(sat, None) == "5 - 8 DE SEPTIEMBRE"
    assert sound.label(date(2026, 10, 31), date(2026, 11, 3)) == "31 DE OCTUBRE AL 3 DE NOVIEMBRE"


def test_week_bounds_and_group_number():
    assert availability.week_bounds(date(2026, 12, 10)) == (date(2026, 12, 7), date(2026, 12, 13))
    assert availability._group_number("Grupo 4") == 4
    assert availability._group_number("Sin número") is None


# ── Analizador del PDF / página de la guía ───────────────────────────────────

def test_parse_spanish_week_range_same_month():
    start, end = pdf_parser._parse_spanish_week_range("3-9 de noviembre", 2026)
    assert (start, end) == (datetime(2026, 11, 3), datetime(2026, 11, 9))


def test_parse_spanish_week_range_crosses_year():
    start, end = pdf_parser._parse_spanish_week_range("29 de diciembre a 4 de enero", 2026)
    assert (start, end) == (datetime(2026, 12, 29), datetime(2027, 1, 4))


def test_parse_spanish_week_range_none():
    assert pdf_parser._parse_spanish_week_range("sin fechas", 2026) is None


def test_extract_year_and_normalize():
    assert pdf_parser._extract_year("Guía 2027", 2026) == 2027
    assert pdf_parser._extract_year("sin año", 2026) == 2026
    assert pdf_parser._normalize_text("a\r\n  b\tc") == "a b c"


def test_extract_numbered_parts():
    parts = pdf_parser._extract_numbered_parts("\n1. Empiece conversaciones (3 mins)\n2. Discurso: (5 mins)")
    assert parts == [{"text": "Empiece conversaciones", "minutes": 3}, {"text": "Discurso", "minutes": 5}]


def test_scraper_keeps_order_runs_in_parallel_and_skips_failed_week():
    index = "<main>" + "".join(f'<a href="/es/x/Vida-y-Ministerio-Cristianos-{i}/">w{i}</a>' for i in range(8)) + "</main>"

    class Resp:
        text = index

        def raise_for_status(self):
            pass

    def fake_fetch(url, timeout=10):
        time.sleep(0.2)
        if url.endswith("-3/"):
            raise RuntimeError("falla una semana")
        return url

    with mock.patch.object(mwb_scraper.requests, "get", return_value=Resp()), \
            mock.patch.object(mwb_scraper, "fetch_html_text", fake_fetch), \
            mock.patch.object(mwb_scraper, "parse_mwb_text", lambda text, url: [{"url": url}]):
        t0 = time.time()
        out = mwb_scraper.parse_mwb_from_url("http://x")
        elapsed = time.time() - t0
    assert [o["url"][-2] for o in out] == ["0", "1", "2", "4", "5", "6", "7"]
    assert elapsed < 1.2  # 8 páginas de 0,2 s en paralelo (4 a la vez) ≈ 0,4 s
