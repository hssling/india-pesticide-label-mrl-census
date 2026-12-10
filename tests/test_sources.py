import fitz
import pandas as pd
import pytest

import lmc.sources as S
from lmc.sources import (REGISTER_COLUMNS, SourceError, extract_text, ingest_local,
                         recheck, sha256_file, sniff_kind, validate_register)


def test_sniff_kind_detects_html_impostor(tmp_path):
    p = tmp_path / "x.pdf"
    p.write_bytes(b'<!DOCTYPE HTML PUBLIC "-//IETF//DTD HTML 2.0//EN">\n<title>404 Not Found</title>')
    assert sniff_kind(p) == "html"
    with pytest.raises(SourceError) as e:
        ingest_local("fssai_ctr_compendium_2020", p, tmp_path / "dest", "pdf")
    assert "fssai_ctr_compendium_2020" in str(e.value) and "html" in str(e.value)


def test_sha256_known(tmp_path):
    p = tmp_path / "a.bin"
    p.write_bytes(b"abc")
    assert sha256_file(p) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_recheck_reports_change_without_overwrite(tmp_path, monkeypatch):
    dest = tmp_path / "sources"
    dest.mkdir()
    f = dest / "s1.pdf"
    f.write_bytes(b"%PDF-old")
    old = sha256_file(f)
    monkeypatch.setattr(S, "_download", lambda url: b"%PDF-new")
    reg = pd.DataFrame([{c: "" for c in REGISTER_COLUMNS}])
    reg.loc[0, ["source_id", "fetch_method", "url", "local_file", "sha256"]] = [
        "s1", "script", "http://x/s1.pdf", str(f), old]
    out = recheck(reg, dest)
    assert out.loc[0, "status"] == "changed"
    assert out.loc[0, "old_sha256"] == old
    assert f.read_bytes() == b"%PDF-old"


def test_validate_register_flags_duplicates_and_bad_side(tmp_path):
    rows = []
    for sid, side in [("a", "cibrc"), ("a", "fssai"), ("b", "vet")]:
        r = {c: "" for c in REGISTER_COLUMNS}
        r.update(source_id=sid, side=side, fetch_method="script")
        rows.append(r)
    problems = validate_register(pd.DataFrame(rows))
    text = " ".join(problems)
    assert "duplicate" in text and "side" in text


def test_extract_text_pages(tmp_path):
    pdf = tmp_path / "t.pdf"
    doc = fitz.open()
    for t in ("first page", "second page"):
        doc.new_page().insert_text((72, 72), t)
    doc.save(pdf)
    doc.close()
    n = extract_text("t", pdf, tmp_path / "text")
    assert n == 2
    assert (tmp_path / "text" / "t" / "p001.txt").exists()
    assert (tmp_path / "text" / "t" / "p002.txt").exists()


class _Resp:
    def __init__(self, status, headers):
        self.status_code = status
        self.headers = headers


def test_wayback_save_reads_redirect_location(monkeypatch):
    # Observed 6 Dec 2026: /save/ answers 302 with a lower-case 'location' header and no
    # Content-Location; following the redirect loses the snapshot address.
    seen = {}

    def fake_get(url, headers=None, timeout=None, allow_redirects=True):
        seen["allow_redirects"] = allow_redirects
        return _Resp(302, {"location": "https://web.archive.org/web/20261205204200/https://x.org/a.pdf"})

    monkeypatch.setattr(S.requests, "get", fake_get)
    assert S.wayback_save("https://x.org/a.pdf") == "https://web.archive.org/web/20261205204200/https://x.org/a.pdf"
    assert seen["allow_redirects"] is False


def test_wayback_save_relative_content_location(monkeypatch):
    monkeypatch.setattr(S.requests, "get", lambda *a, **k: _Resp(200, {"Content-Location": "/web/2026/https://x.org/a.pdf"}))
    assert S.wayback_save("https://x.org/a.pdf") == "https://web.archive.org/web/2026/https://x.org/a.pdf"


def test_wayback_save_no_snapshot_is_failed(monkeypatch):
    monkeypatch.setattr(S.requests, "get", lambda *a, **k: _Resp(200, {}))
    assert S.wayback_save("https://x.org/a.pdf").startswith("failed")


def test_sniff_kind_skips_leading_html_comments(tmp_path):
    """ADD-10: Drupal theme-debug output puts comments (and a BOM) before the doctype; still html."""
    from lmc.sources import sniff_kind
    f = tmp_path / "p.html"
    f.write_bytes(b"\n\n<!-- THEME DEBUG -->\n<!-- CALL: theme('html') -->\n\xef\xbb\xbf<!DOCTYPE html>\n<html>")
    assert sniff_kind(f) == "html"
    g = tmp_path / "q.html"
    g.write_bytes(b"<!-- only a comment -->\nnot html at all")
    assert sniff_kind(g) == "other"


def test_validate_register_accepts_network_sides_and_local_copies(tmp_path):
    rows = []
    for sid, side, how in [("mup_insecticide", "cibrc", "local"), ("fssai_ctr_compendium_2017", "fssai", "local"),
                           ("codex_cxa4", "codex", "script"), ("cse_2013", "context", "script"),
                           ("fssai_ctr_compendium_2020", "fssai", "author")]:
        r = {c: "" for c in REGISTER_COLUMNS}
        r.update(source_id=sid, side=side, fetch_method=how)
        rows.append(r)
    assert validate_register(pd.DataFrame(rows), root=tmp_path) == []


def test_register_has_no_aacods_columns():
    assert not [c for c in REGISTER_COLUMNS if c.startswith("aacods")]


def test_json_source_is_archived_as_json(tmp_path):
    from lmc.sources import sniff_kind
    p = tmp_path / "gho.bin"
    p.write_bytes(b'{"value": [{"SpatialDim": "IND"}]}')
    assert sniff_kind(p) == "json"
    dest = ingest_local("gho_amr_infect_ecoli", p, tmp_path / "dest", "json")
    assert dest.name == "gho_amr_infect_ecoli.json"


def test_recheck_covers_local_rows_and_detects_error_pages(tmp_path):
    import lmc.sources as S2
    f = tmp_path / "a.pdf"
    f.write_bytes(b"%PDF-old")
    reg = pd.DataFrame([{**{c: "" for c in REGISTER_COLUMNS}, "source_id": "mup_insecticide", "fetch_method": "local",
                         "url": "https://x/amr30.pdf", "local_file": str(f), "sha256": S2.sha256_file(f)}])
    out = S2.recheck(reg, tmp_path, fetcher=lambda url: b"<!DOCTYPE html><title>Error</title>", save=True)
    assert out.loc[0, "status"] == "error_page"
    assert not (tmp_path / "a.cutoff.pdf").exists()
