"""Aturan bawaan per engine (format TOML). Disimpan sebagai teks di modul Python agar ikut terkemas
di aplikasi Android tanpa file data terpisah. Pengguna bisa menimpa dengan <akar NgertiGame>/rules/<engine>.toml
(lihat rules.export_rules untuk menulis templatnya).

Kunci yang dikenal:
  source_priority  : urutan format sumber; tabel lokalisasi resmi didahulukan dari pemindaian bebas
  field_whitelist  : bila tidak kosong, hanya field ini yang diambil (nama field/properti/kolom)
  field_blacklist  : field yang tidak pernah diambil
  protect          : regex token tambahan yang dilindungi dari terjemahan (selain pola dasar)
  strip            : regex markup yang dibuang untuk tampilan pratinjau (tidak mengubah file)
  reject           : regex; string yang cocok ditolak sebagai bukan teks
  min_confidence   : batas skor (0..1) agar segmen dianggap teks pemain
"""

COMMON = r"""
min_confidence = 0.5
source_priority = ["po", "csv", "rpgmv", "renpy", "ks", "twine_html", "twee", "godot_scene", "unity_yaml",
                   "gm_strings", "json", "ini"]
field_whitelist = []
field_blacklist = ["id", "key", "keys", "type", "path", "file", "filename", "image", "img", "icon", "sound", "audio",
                   "bgm", "bgs", "se", "me", "font", "url", "href", "src", "class", "style", "color", "colour",
                   "version", "hash", "uuid", "guid", "lang", "locale", "language", "format", "tag", "tags", "sprite",
                   "texture", "material", "shader", "scene", "prefab", "anim", "animation", "script", "uid",
                   "battlerName", "faceName", "characterName", "note", "animationId"]
protect = []
strip = ['<[^<>\n]{1,80}>', '\[/?[A-Za-z_][^\[\]\n]{0,60}\]', '\{[^{}\n]{0,40}\}']
reject = []
"""

RULES = {
    "default": "",
    "rpgmv": r"""
# RPG Maker MV/MZ: perintah 401/405 (dialog/gulir), 102 (pilihan), 320/324/325 (nama), database & System.terms
field_whitelist = ["401", "405", "102", "101", "320", "324", "325", "name", "nickname", "profile", "description",
                   "message1", "message2", "message3", "message4", "gameTitle", "currencyUnit", "displayName",
                   "elements", "skillTypes", "weaponTypes", "armorTypes", "equipTypes", "basic", "commands",
                   "params", "messages"]
protect = ['\\[A-Za-z]+\[[^\]\n]*\]', '\\[.|!^$<>{}\\G]', '%\d+']
strip = ['\\[A-Za-z]+\[[^\]\n]*\]', '\\[.|!^$<>{}G]', '<[A-Za-z/][^<>\n]{0,40}>']
""",
    "renpy": r"""
# Ren'Py: dialog say, pilihan menu, nama pembicara berkutip. Blok python/init/define/screen dilewati extractor.
protect = ['\{[^{}\n]*\}', '\[[^\[\]\n]*\]', '%\([A-Za-z_]\w*\)[sdif]']
strip = ['\{/?[a-z]+(=[^{}\n]*)?\}', '\{[wp](=[\d.]+)?\}']
""",
    "tyrano": r"""
# TyranoScript / KiriKiri (.ks): baris dialog, nama karakter, teks glink/button. Baris @, ; dan *label dilewati.
protect = ['''\[(?:[^\[\]\n"']|"[^"\n]*"|'[^'\n]*')*\]''', '%[^%\s]+%', '(?<![\w])&?(?:f|sf|tf|mp)\.[A-Za-z_][\w.]*']
strip = ['\[[^\[\]\n]*\]']
""",
    "kirikiri": r"""
protect = ['''\[(?:[^\[\]\n"']|"[^"\n]*"|'[^'\n]*')*\]''', '%[^%\s]+%', '(?<![\w])&?(?:f|sf|tf|mp)\.[A-Za-z_][\w.]*']
strip = ['\[[^\[\]\n]*\]', '【[^】\n]*】']
""",
    "twine": r"""
strip = ['<<[^<>]*>>', '<[^<>\n]+>', '\[\[|\]\]|->[^\]\n]*|\|[^\]\n]*']
""",
    "godot": r"""
# Godot: properti teks di .tscn/.tres; path res://, uid://, NodePath tidak diambil
field_whitelist = ["text", "tooltip_text", "hint_tooltip", "placeholder_text", "title", "dialog_text",
                   "window_title", "bbcode_text", "description", "label", "caption"]
protect = ['\[/?[A-Za-z_][^\[\]\n]{0,80}\]', '\{\{?[^{}\n]{0,60}\}?\}', '%[-+ 0-9.]*[sdifcxXo]', '%%', '\$\w+']
strip = ['\[/?[A-Za-z_][^\[\]\n]{0,80}\]']
reject = ['^(res|uid|user)://', '^\^?"?[A-Za-z_]+/[A-Za-z_/]+"?$']
""",
    "unity": r"""
# Unity: field UI YAML/JSON (m_Text, m_text, m_Caption, ...), TextAsset & tabel lokalisasi
field_whitelist = ["m_Text", "m_text", "m_Caption", "m_Title", "m_Message", "m_Description", "m_Placeholder",
                   "text", "Text", "caption", "title", "description", "message", "dialogue", "dialog", "value"]
field_blacklist = ["m_Name", "m_Script", "guid", "fileID", "m_TagString", "m_Shader", "m_FontData"]
protect = ['</?[A-Za-z][^<>\n]{0,60}>', '\{[^{}\n]{0,40}\}', '%[-+ 0-9.]*[sdif]', '\\[nrt]']
strip = ['</?(color|size|b|i|u|s|mark|sprite|link|font|material|voffset|align|alpha|cspace|indent|line-height|margin|noparse|nobr|pos|rotate|space|style|sub|sup|width)(=[^<>\n]*)?>']
reject = ['\b(?:UnityEngine|UnityEditor|System|TMPro)(?:\.[A-Za-z_][\w`]*)+', '^Assets/']
""",
    "unreal": r"""
# Unreal: kolom source/translation dari ekspor .locres (CSV/PO), StringTable CSV
field_whitelist = ["source", "SourceString", "Translation", "translation", "text"]
protect = ['\{[^{}\n]*\}', '<[^<>\n]*>', '</>', '\|(?:plural|gender|hpp|ordinal)\([^()]*\)', '''\\[nrt"']''']
strip = ['<[^<>\n]*>', '</>']
reject = ['^/Game/', '\.uasset$']
""",
    "gamemaker": r"""
# GameMaker: string dari STRG/strings.txt yang lolos filter (identifier GML, path, kode dibuang)
protect = ['''\\[nrt#"']''', '#', '\[[^\[\]\n]{1,40}\]', '%[sd0-9]', '\{[0-9a-zA-Z_]{1,20}\}', '\$[0-9]', '\\c\d+', '~']
strip = ['\\c\d+', '~']
reject = ['^(scr|obj|spr|snd|rm|bg|fnt|tl|path|sh)_\w+$', '^gml_', 'shader_type|gl_FragColor|varying\s']
min_confidence = 0.6
""",
}
