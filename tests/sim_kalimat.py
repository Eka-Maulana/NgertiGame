"""Kumpulan kalimat karangan sendiri untuk simulasi (tidak diambil dari game mana pun)."""
import os
import re
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sim_asisten.py"), encoding="utf-8").read()
exec(compile(_src[_src.index("JA = ["):_src.index("def tulis(g, rel")], "kalimat", "exec"))
PENDEK_EN = ["Start Game", "Options", "Quit", "Load Game", "Credits", "Continue?", "Yes", "No", "Inventory", "Save", "Back", "New Journey", "Audio", "Controls", "Resume"]
PENDEK_JA = ["はじめる", "設定", "やめる", "つづきから", "もどる", "はい", "いいえ", "持ち物", "保存", "音量"]
