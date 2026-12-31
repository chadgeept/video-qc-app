"""The design system: every color, and the look of each kind of part.

To change the palette, change the colors at the top. Nothing else in the app names
a color of its own.
"""

from PySide6.QtGui import QColor, QPalette

INK = "#f1f2f6"  # main text
SOFT = "#a9aebf"  # text that matters less
NIGHT = "#111217"  # behind everything
PANEL = "#181a21"
RAISED = "#22252f"  # buttons, and the row that is open
HOVER = "#2d313d"
LINE = "#2d313d"  # thin lines between things
EDGE = "#747a90"  # outlines that people need to see

ACCENT = "#8e92ff"  # the main button on each screen, and progress
ACCENT_BRIGHT = "#a9acff"
ON_ACCENT = "#0d0e1c"
LOGO_LIGHT = "#b3a4ff"  # the app's icon fades from this
LOGO_DEEP = "#6a74ff"  # to this

# What a color means is the same everywhere, and always comes with an icon and words.
TONES = {
    "fix": "#ff7f7f",
    "check": "#f5bc52",
    "note": "#72b9ff",
    "ok": "#62d6a0",
}

# Every pair of text color and background that the app uses. A test makes sure
# that each one is easy to read.
TEXT_PAIRS = [
    *((color, ground) for color in (INK, SOFT, *TONES.values())
      for ground in (NIGHT, PANEL, RAISED)),
    (INK, HOVER), (ON_ACCENT, ACCENT), (ON_ACCENT, ACCENT_BRIGHT),
]

_TONES = "\n".join(
    f'QLabel[tone="{name}"] {{ color: {color}; }}' for name, color in TONES.items())

STYLE = f"""
* {{ color: {INK}; font-size: 15px; }}
QMainWindow, QDialog, #page, QScrollArea, QSplitter {{
    background: {NIGHT}; border: none;
}}
#huge {{ font-size: 30px; font-weight: 600; }}
#title {{ font-size: 24px; font-weight: 600; }}
#heading {{ font-size: 21px; font-weight: 600; }}
#strong {{ font-weight: 600; }}
#soft {{ color: {SOFT}; }}
#small {{ font-size: 13px; }}
#softSmall {{ color: {SOFT}; font-size: 13px; }}
{_TONES}
QLabel[tone="quiet"] {{ color: {SOFT}; }}

#drop {{ background: {PANEL}; border: 2px dashed {EDGE}; border-radius: 12px; }}
#drop[active="true"] {{ background: {RAISED}; border: 2px solid {ACCENT}; }}

#panel, #list {{ background: {PANEL}; }}
#panel {{ border-radius: 10px; }}
#panel QScrollArea {{ background: {PANEL}; }}
#issue {{ border: none; border-top: 1px solid {LINE}; }}
#issue[open="true"] {{ background: {RAISED}; }}
#part {{ color: {SOFT}; font-size: 13px; font-weight: 600; padding: 14px 18px 6px; }}
#foot {{ border: none; border-top: 1px solid {LINE}; }}
QSplitter::handle {{ background: {NIGHT}; }}
QSplitter::handle:hover {{ background: {LINE}; }}

QPushButton {{
    background: {RAISED}; border: 2px solid {RAISED}; border-radius: 8px;
    padding: 9px 18px; font-weight: 600;
}}
QPushButton:hover {{ background: {HOVER}; border-color: {HOVER}; }}
QPushButton:focus {{ border-color: {INK}; }}
QPushButton::menu-indicator {{ image: none; }}
QPushButton#main {{ background: {ACCENT}; border-color: {ACCENT}; color: {ON_ACCENT}; }}
QPushButton#main:hover {{ background: {ACCENT_BRIGHT}; border-color: {ACCENT_BRIGHT}; }}
QPushButton#main:focus {{ border-color: {INK}; }}
QPushButton#plain {{
    background: transparent; border-color: transparent; color: {SOFT};
    padding: 9px 10px; font-weight: 400;
}}
QPushButton#plain:hover {{ color: {INK}; }}
QPushButton#plain:focus {{ border-color: {INK}; }}
QPushButton#filter {{
    background: transparent; border-color: transparent; padding: 5px 12px;
}}
QPushButton#filter:checked {{ background: {RAISED}; border-color: {RAISED}; }}
QPushButton#filter:focus {{ border-color: {INK}; }}
QPushButton#small {{
    background: {HOVER}; border-color: {HOVER}; padding: 5px 12px; font-size: 13px;
}}
QPushButton#small:hover {{ border-color: {EDGE}; }}
QPushButton#small:focus {{ border-color: {INK}; }}
QPushButton#row {{
    background: transparent; border: 2px solid transparent; border-radius: 0;
    padding: 0; font-weight: 400;
}}
QPushButton#row:hover {{ background: {RAISED}; }}
QPushButton#row:focus {{ border-color: {INK}; }}

QLineEdit, QComboBox {{
    background: {RAISED}; border: 2px solid {EDGE}; border-radius: 8px;
    padding: 7px 11px; selection-background-color: {ACCENT};
    selection-color: {ON_ACCENT};
}}
QLineEdit:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 34px; }}
QComboBox QAbstractItemView, QMenu {{
    background: {RAISED}; border: 1px solid {EDGE}; outline: none;
    selection-background-color: {ACCENT}; selection-color: {ON_ACCENT};
}}
QMenu {{ padding: 6px; }}
QMenu::item {{ padding: 9px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {ACCENT}; color: {ON_ACCENT}; }}
QMenu::item:disabled {{ color: {SOFT}; background: transparent; }}
QCheckBox {{ spacing: 10px; }}
QCheckBox::indicator {{
    width: 20px; height: 20px; border: 2px solid {EDGE}; border-radius: 6px;
    background: {RAISED};
}}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QCheckBox::indicator:focus {{ border-color: {INK}; }}

QProgressBar {{ background: {RAISED}; border: none; border-radius: 5px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 5px; }}

QToolTip {{ background: {RAISED}; color: {INK}; border: 1px solid {EDGE}; }}

QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{
    background: {EDGE}; border-radius: 4px; min-height: 32px; margin: 1px;
}}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""


def palette() -> QPalette:
    """Colors for the few parts that the style sheet doesn't draw."""
    made = QPalette()
    for role, color in {
        QPalette.ColorRole.Window: NIGHT,
        QPalette.ColorRole.Base: RAISED,
        QPalette.ColorRole.Button: RAISED,
        QPalette.ColorRole.WindowText: INK,
        QPalette.ColorRole.Text: INK,
        QPalette.ColorRole.ButtonText: INK,
        QPalette.ColorRole.PlaceholderText: SOFT,
        QPalette.ColorRole.Highlight: ACCENT,
        QPalette.ColorRole.HighlightedText: ON_ACCENT,
        QPalette.ColorRole.Accent: ACCENT,
    }.items():
        made.setColor(role, QColor(color))
    return made
