"""Catálogo curado de listas públicas (core/public_sources.py)."""
import pytest

from core import channels, public_sources as ps


def test_country_url_matches_default_catalog_source():
    assert ps.source_url(ps.KIND_COUNTRY, "FR") == channels.playlist_url_for("FR")


@pytest.mark.parametrize("kind,key,expected", [
    (ps.KIND_CATEGORY, "news", "https://iptv-org.github.io/iptv/categories/news.m3u"),
    (ps.KIND_LANGUAGE, "spa", "https://iptv-org.github.io/iptv/languages/spa.m3u"),
    (ps.KIND_REGION, "hispam", "https://iptv-org.github.io/iptv/regions/hispam.m3u"),
])
def test_curated_urls(kind, key, expected):
    assert ps.source_url(kind, key) == expected


@pytest.mark.parametrize("kind,key", [
    (ps.KIND_CATEGORY, "../../evil"),
    (ps.KIND_LANGUAGE, "xx"),
    (ps.KIND_COUNTRY, "ZZZ"),
    ("otro", "news"),
])
def test_unknown_entries_never_build_a_url(kind, key):
    assert ps.source_url(kind, key) is None


def test_every_kind_has_entries_and_resolvable_urls():
    for kind, _label in ps.KIND_LABELS:
        entries = ps.entries_for(kind)
        assert entries
        for key, _name in entries:
            assert ps.source_url(kind, key).startswith("https://iptv-org.github.io/iptv/")
