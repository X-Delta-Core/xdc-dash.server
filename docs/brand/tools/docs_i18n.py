"""Textos dos SVG da documentação noutros idiomas além de inglês e português de Portugal.

Inglês (en) e português (pt) estão escritos diretamente em build_docs_assets.py e build_docs_pages.py. Os outros idiomas
vivem cada um no seu ficheiro, i18n/<código>.py, com um dicionário `T` que tem as mesmas chaves para todos:
pt-BR em i18n/br.py, espanhol em i18n/es.py, francês em i18n/fr.py e alemão em i18n/de.py.

`pick(tabela, lang, chave)` devolve tabela[lang] quando o idioma está escrito no gerador, ou T[chave] do ficheiro do
idioma. Assim os geradores continuam iguais para en/pt e os outros idiomas acrescentam-se sem mexer no código de desenho.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXTRA_LANGS = ("br", "es", "fr", "de")
DOC_LANGS = ("en", "pt") + EXTRA_LANGS
_cache: dict[str, dict] = {}


def extra(lang: str) -> dict:
    """O dicionário T de i18n/<lang>.py (vazio se o ficheiro ainda não existir)."""
    if lang not in _cache:
        path = HERE / "i18n" / f"{lang}.py"
        if not path.exists():
            _cache[lang] = {}
        else:
            spec = importlib.util.spec_from_file_location(f"docs_i18n_{lang}", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _cache[lang] = mod.T
    return _cache[lang]


def available() -> tuple[str, ...]:
    """en, pt e os idiomas extra que já têm ficheiro."""
    return ("en", "pt") + tuple(lang for lang in EXTRA_LANGS if extra(lang))


def pick(table: dict, lang: str, key: str):
    if lang in table:
        return table[lang]
    data = extra(lang)
    if key not in data:
        raise KeyError(f"i18n/{lang}.py não tem a chave {key!r}")
    return data[key]
