"""Dark, glass-style theme. Colours are defined once as tokens."""

from __future__ import annotations

TOKENS = {
    "bg": "#070b14",
    "bg_alt": "#0c1322",
    "glass": "rgba(22, 32, 54, 0.72)",
    "glass_border": "rgba(120, 170, 255, 0.16)",
    "text": "#e6edf7",
    "text_dim": "#8a98b3",
    "accent": "#3ee6ff",
    "accent_2": "#8b5cff",
    "ok": "#35e39b",
    "warn": "#ffc247",
    "err": "#ff5c7a",
}

STATE_COLORS = {
    "idle": TOKENS["text_dim"],
    "stopped": TOKENS["text_dim"],
    "opening": TOKENS["warn"],
    "reconnecting": TOKENS["warn"],
    "streaming": TOKENS["ok"],
    "error": TOKENS["err"],
}


def stylesheet() -> str:
    t = TOKENS
    return f"""
QWidget {{ background: transparent; color: {t["text"]}; font-family: 'Segoe UI', 'Inter', sans-serif;
           font-size: 13px; }}
QMainWindow, #Root {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
           stop:0 {t["bg"]}, stop:1 {t["bg_alt"]}); }}
#Sidebar {{ background: rgba(10, 16, 30, 0.85); border-right: 1px solid {t["glass_border"]}; }}
#Brand {{ font-size: 17px; font-weight: 700; letter-spacing: 3px; color: {t["accent"]};
           padding: 18px 16px 22px 18px; }}
QPushButton#Nav {{ text-align: left; padding: 10px 18px; border: none; border-radius: 0;
           background: transparent; border-left: 3px solid transparent;
           color: {t["text_dim"]}; font-size: 13px; }}
QPushButton#Nav:hover {{ color: {t["text"]}; background: rgba(62, 230, 255, 0.05); }}
QPushButton#Nav:checked {{ color: {t["text"]}; border-left: 3px solid {t["accent"]};
           background: rgba(62, 230, 255, 0.09); }}
#Card {{ background: {t["glass"]}; border: 1px solid {t["glass_border"]}; border-radius: 14px; }}
#CardTitle {{ color: {t["text_dim"]}; font-size: 11px; letter-spacing: 1.5px; }}
#StatValue {{ font-size: 24px; font-weight: 600; }}
#PageTitle {{ font-size: 22px; font-weight: 600; }}
#Dim {{ color: {t["text_dim"]}; }}
#Badge {{ border: 1px solid {t["glass_border"]}; border-radius: 10px; padding: 3px 10px;
           color: {t["text_dim"]}; }}
QPushButton {{ background: rgba(62, 230, 255, 0.10); border: 1px solid rgba(62, 230, 255, 0.35);
           border-radius: 8px; padding: 7px 16px; color: {t["text"]}; }}
QPushButton:hover {{ background: rgba(62, 230, 255, 0.18); }}
QPushButton:disabled {{ color: {t["text_dim"]}; border-color: {t["glass_border"]}; }}
QPushButton#Danger {{ background: rgba(255, 92, 122, 0.12); border-color: rgba(255, 92, 122, 0.45); }}
QComboBox, QSpinBox {{ background: rgba(5, 9, 18, 0.7); border: 1px solid {t["glass_border"]};
           border-radius: 7px; padding: 5px 8px; min-height: 20px; }}
QComboBox QAbstractItemView {{ background: {t["bg_alt"]}; selection-background-color: rgba(62,230,255,0.2); }}
QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid rgba(62, 230, 255, 0.45);
           border-radius: 4px; background: rgba(5, 9, 18, 0.7); }}
QCheckBox::indicator:checked {{ background: {t["accent"]}; border-color: {t["accent"]}; }}
QScrollArea {{ border: none; }}
QToolTip {{ background: {t["bg_alt"]}; color: {t["text"]}; border: 1px solid {t["glass_border"]}; }}
"""
