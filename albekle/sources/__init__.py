"""Fiyat kaynakları. Her modül `fetch_category(session, spec)` sunar."""

from __future__ import annotations

from . import lcw, migros, sok

SOURCES = {
    "migros": {"label": "Migros", "module": migros},
    "sok": {"label": "Şok", "module": sok},
    "lcw": {"label": "LC Waikiki", "module": lcw},
}
