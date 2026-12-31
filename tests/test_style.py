"""Tests that the colors are easy to read."""

import pytest

from video_qc.ui.style import TEXT_PAIRS


def brightness(color):
    """How bright a color looks, by the web accessibility rules (WCAG)."""
    parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4
               for p in parts)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


@pytest.mark.parametrize("text, background", TEXT_PAIRS)
def test_text_stands_out_from_its_background(text, background):
    light, dark = sorted((brightness(text), brightness(background)), reverse=True)
    assert (light + 0.05) / (dark + 0.05) >= 4.5  # the usual minimum for text
