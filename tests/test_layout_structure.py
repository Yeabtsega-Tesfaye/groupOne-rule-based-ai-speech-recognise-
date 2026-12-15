"""Structural CSS & DOM layout invariants for the redesigned single-file UI."""

from pathlib import Path

INDEX_HTML = Path(__file__).resolve().parent.parent / "app" / "static" / "index.html"


def test_structural_layout_grid_and_pinning():
    html = INDEX_HTML.read_text(encoding="utf-8")

    # App shell pinned to 100dvh with strict minmax(0, 1fr) middle row
    assert "height: 100dvh;" in html
    assert "overflow: hidden;" in html
    assert "grid-template-rows: auto minmax(0, 1fr) auto;" in html
    assert "[hidden] {\n      display: none !important;\n    }" in html

    # Hero layers fixed out of flow
    assert ".hero-canvas,\n    .film-grain,\n    .vignette {\n      position: fixed;\n      inset: 0;" in html

    # Top bar houses wordmark, 6-glyph mode bar (collapsed <720px), and status strip
    assert 'id="mode-bar"' in html
    assert "@media (max-width: 719px)" in html
    assert "radial-menu" not in html

    # Subtitles bounded at 45dvh with themed thin scrollbar and top fade when overflowing
    assert "max-height: min(45dvh, 100%);" in html
    assert "overflow-y: auto;" in html
    assert "scrollbar-width: thin;" in html
    assert "::-webkit-scrollbar" in html
    assert ".subtitle-stage.has-overflow" in html

    # Dock includes safe-area bottom inset
    assert "padding-bottom: max(var(--space-3), env(safe-area-inset-bottom));" in html
