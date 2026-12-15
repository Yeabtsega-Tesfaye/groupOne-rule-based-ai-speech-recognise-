"""Structural CSS & DOM layout invariants for the redesigned single-file UI."""

from pathlib import Path

INDEX_HTML = Path(__file__).resolve().parent.parent / "app" / "static" / "index.html"


def test_structural_layout_grid_and_pinning():
    html = INDEX_HTML.read_text(encoding="utf-8")

    # App shell pinned to 100dvh with 4 non-overlapping rows: top / band / subtitles / dock
    assert "height: 100dvh;" in html
    assert "overflow: hidden;" in html
    assert "grid-template-rows: auto clamp(72px, 14dvh, 170px) minmax(0, 1fr) auto;" in html
    assert "[hidden] {\n      display: none !important;\n    }" in html

    # Blinds scene removed completely; dedicated visualizer band & fixed atmosphere kept
    assert "hero-canvas" not in html
    assert "SLAT_COUNT" not in html
    assert 'id="visualizer-band"' in html
    assert 'id="bar-canvas"' in html
    assert ".band-glow" in html
    assert ".film-grain,\n    .vignette {\n      position: fixed;\n      inset: 0;" in html

    # Top bar houses wordmark, 6-glyph mode bar (collapsed <720px), and status strip
    assert 'id="mode-bar"' in html
    assert "@media (max-width: 719px)" in html
    assert "radial-menu" not in html

    # Subtitle row has soft gradient scrim, bounded height, thin scrollbar and overflow fade
    assert "linear-gradient(" in html
    assert "max-height: 100%;" in html
    assert "overflow-y: auto;" in html
    assert "scrollbar-width: thin;" in html
    assert "::-webkit-scrollbar" in html
    assert ".subtitle-stage.has-overflow" in html

    # Dock includes safe-area bottom inset
    assert "padding-bottom: max(var(--space-3), env(safe-area-inset-bottom));" in html
