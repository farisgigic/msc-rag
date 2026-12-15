"""tools/sync_ibu_docs.py (offline: a saved page structure, no downloads) and the chat's source links."""

import json
import sys
from pathlib import Path

from webapp1.chat_service import source_links

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import sync_ibu_docs as sync  # noqa: E402

PAGE = """<html><script id="__NEXT_DATA__" type="application/json">{}</script></html>""".format(json.dumps({
    "props": {"pageProps": {"documents": [
        {"attributes": {"Name": "Pravila studiranja za prvi ciklus studija", "Category": ["Rules"],
                        "Link": "https://drive.google.com/file/d/AAA111/view?usp=sharing"}},
        {"attributes": {"Name": "Pravilnik o biblioteci", "Category": "list",
                        "Link": "https://drive.google.com/file/d/BBB222/view"}},
        {"attributes": {"Name": "Pravilnik o biblioteci", "Category": "list",
                        "Link": "https://docs.google.com/document/d/CCC333/edit"}},
        {"attributes": {"Name": "Kalendar", "Category": None, "Link": "https://x.digitaloceanspaces.com/k.pdf"}},
        {"attributes": {"Name": "Bez linka", "Link": ""}},
    ]}}}))


def test_parse_documents_and_keys():
    docs = sync.parse_documents(PAGE)
    assert [d["key"] for d in docs] == ["AAA111", "BBB222", "CCC333", "https://x.digitaloceanspaces.com/k.pdf"]
    assert docs[0]["category"] == "Rules" and docs[2]["url"].startswith("https://docs.google.com")


def test_download_urls():
    assert sync.download_url("https://drive.google.com/file/d/AAA111/view").endswith("id=AAA111&export=download&confirm=t")
    assert sync.download_url("https://docs.google.com/document/d/CCC333/edit").endswith("CCC333/export?format=pdf")
    assert sync.download_url("https://x.digitaloceanspaces.com/k.pdf") == "https://x.digitaloceanspaces.com/k.pdf"


def test_safe_filename_dedupes_and_cleans():
    taken = set()
    assert sync.safe_filename("Pravilnik o biblioteci", "BBB222", taken) == "Pravilnik o biblioteci.pdf"
    assert sync.safe_filename("Pravilnik o biblioteci", "CCC333", taken) == "Pravilnik o biblioteci (CCC333).pdf"
    assert sync.safe_filename("Pravila: 2/3 ciklus ", "X", taken) == "Pravila 2 3 ciklus.pdf"


def test_classify_reports_undecided_and_missing():
    docs = sync.parse_documents(PAGE)
    sources = {"include": [{"key": "AAA111"}, {"key": "GONE"}], "exclude": [{"key": "BBB222"}]}
    g = sync.classify(docs, sources)
    assert [d["key"] for d in g["include"]] == ["AAA111"]
    assert [d["key"] for d in g["exclude"]] == ["BBB222"]
    assert {d["key"] for d in g["new"]} == {"CCC333", "https://x.digitaloceanspaces.com/k.pdf"}  # never added silently
    assert [d["key"] for d in g["missing"]] == ["GONE"]


def test_source_links(tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "documents": [{"filename": "Pravila studiranja za prvi ciklus studija.pdf", "url": "https://drive/AAA"},
                      {"filename": "IBU STUDENTSKI VODIČ.pdf", "url": "https://cdn.ibu/vodic.pdf"}],
        "local": [{"filename": "Pravilnik o disciplinskoj odgovornosti.pdf", "url": "https://drive/DDD"},
                  {"filename": "Kurikulum - IT - semestar 1.html", "url": None}]}), encoding="utf-8")
    retrievals = [{"doc_key": "Pravila studiranja za prvi ciklus studija.pdf#p5"},
                  {"doc_key": "Pravilnik o disciplinskoj odgovornosti.pdf#p0"},
                  {"doc_key": "Kurikulum - IT - semestar 1.html"},
                  {"doc_key": "IBU STUDENTSKI VODIČ.pdf#p7"}]
    labels = ["Kurikulum - IT - semestar 1.html", "Pravila studiranja za prvi ciklus studija, str. 6",
              "Pravilnik o disciplinskoj odgovornosti, str. 1", "IBU STUDENTSKI VODIČ, str. 8"]
    assert source_links(labels, retrievals, str(manifest)) == [
        {"label": "Kurikulum - IT - semestar 1.html", "url": None},
        {"label": "Pravila studiranja za prvi ciklus studija, str. 6", "url": "https://drive/AAA"},
        {"label": "Pravilnik o disciplinskoj odgovornosti, str. 1", "url": "https://drive/DDD"},
        {"label": "IBU STUDENTSKI VODIČ, str. 8", "url": "https://cdn.ibu/vodic.pdf#page=8"},  # direct PDF: page
    ]
    assert source_links(["x"], [], str(tmp_path / "missing.json")) == [{"label": "x", "url": None}]
