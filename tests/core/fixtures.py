"""Fixture dummy buatan sendiri untuk uji core/ (tidak memakai data game asli)."""
from __future__ import annotations

import io
import json
import os
import pickle
import struct
import zipfile
import zlib


def write(path: str, data, encoding: str = "utf-8") -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode(encoding))
    return path


def mv_layout(obj) -> str:
    """Tata letak seperti editor RPG Maker MV (satu baris per elemen, event peta per baris)."""
    c = lambda v: json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    if isinstance(obj, list):
        return "[\n" + ",\n".join(c(v) for v in obj) + "\n]"
    parts = []
    for k, v in obj.items():
        if k == "events":
            parts.append(c(k) + ":[\n" + ",\n".join(c(e) for e in v) + "\n]")
        else:
            parts.append(c(k) + ":" + c(v))
    return "{\n" + ",\n".join(parts) + "\n}"


def make_rpgmv(root: str) -> str:
    d = os.path.join(root, "www", "data")
    write(os.path.join(root, "www", "js", "rpg_core.js"), "// dummy")
    write(os.path.join(d, "System.json"), mv_layout({
        "gameTitle": "テストゲーム", "currencyUnit": "G", "elements": ["", "炎", "氷"],
        "terms": {"basic": ["レベル", "Lv"], "commands": ["戦う", None], "params": ["最大HP"],
                  "messages": {"actionFailure": "%1には効かなかった！"}}}))
    write(os.path.join(d, "Actors.json"), mv_layout([None, {"id": 1, "name": "ハロルド", "nickname": "",
                                                            "profile": "勇者。\n二行目。"}]))
    write(os.path.join(d, "Items.json"), mv_layout([None, {"id": 1, "name": "ポーション",
                                                           "description": "HPを\\C[2]500\\C[0]回復する。"}]))
    page = {"list": [
        {"code": 101, "indent": 0, "parameters": ["Actor1", 0, 0, 2, "ハロルド"]},
        {"code": 401, "indent": 0, "parameters": ["こんにちは、\\N[1]！"]},
        {"code": 401, "indent": 0, "parameters": ["いい天気だね。"]},
        {"code": 102, "indent": 0, "parameters": [["はい", "いいえ"], 1, 0, 2, 0]},
        {"code": 105, "indent": 0, "parameters": [2, False]},
        {"code": 405, "indent": 0, "parameters": ["むかしむかし"]},
        {"code": 0, "indent": 0, "parameters": []}]}
    write(os.path.join(d, "Map001.json"), mv_layout({
        "displayName": "始まりの村", "data": [0, 0, 0],
        "events": [None, {"id": 1, "name": "EV001", "pages": [page]}]}))
    write(os.path.join(d, "MapInfos.json"), mv_layout([None, {"id": 1, "name": "MAP001"}]))
    write(os.path.join(d, "CommonEvents.json"), mv_layout([None, {"id": 1, "name": "共通", "list": [
        {"code": 101, "indent": 0, "parameters": ["", 0, 0, 2]},
        {"code": 401, "indent": 0, "parameters": ["共通イベントです。"]},
        {"code": 0, "indent": 0, "parameters": []}]}]))
    return d


RPY = '''define e = Character("Eileen")
label start:
    scene bg room
    e "こんにちは、[player]！{w}元気？"
    "ナレーションです。"
    menu:
        "どこへ行く？"
        "町へ" if gold > 0:
            jump town
        "家へ":
            return
    $ renpy.notify("通知")
init python:
    x = "コード内の文字列"
'''


def make_renpy(root: str) -> str:
    g = os.path.join(root, "game")
    write(os.path.join(g, "script.rpy"), RPY)
    write(os.path.join(g, "script.rpyc"), b"RENPY RPC2\x00compiled-dummy")
    write(os.path.join(g, "tl", "english", "script.rpy"), 'translate english start_1:\n    e "Hello"\n')
    return g


TWINE_HTML = ('<html><body><tw-storydata name="Cerita" startnode="1" format="SugarCube">'
              '<script role="script" id="twine-user-script">var a = "x";</script>'
              '<tw-passagedata pid="1" name="Start" tags="" position="0,0">Welcome to the &quot;town&quot;.\n'
              '&lt;&lt;set $gold to 5&gt;&gt;\n'
              'You have $gold coins. [[Go to market-&gt;Market]]\n'
              '\n'
              '[[Market]]</tw-passagedata>'
              '<tw-passagedata pid="2" name="Market" tags="" position="100,0">The market is busy &amp; loud.</tw-passagedata>'
              '<tw-passagedata pid="3" name="Style" tags="stylesheet" position="0,0">body { color: red }</tw-passagedata>'
              '</tw-storydata></body></html>')

TWEE = """:: StoryTitle
Kisah Uji

:: Start [awal]
Halo, pengembara.
<<if $x>>Sudah datang lagi.<</if>>
[[Masuk->Ruang]]

:: Ruang {"position":"10,10"}
Ruangan ini gelap.
"""


def make_twine(root: str) -> None:
    write(os.path.join(root, "story.html"), TWINE_HTML)
    write(os.path.join(root, "src", "story.twee"), TWEE)


PO = '''msgid ""
msgstr ""
"Content-Type: text/plain; charset=UTF-8\\n"

#: menu.gd:10
msgid "Start Game"
msgstr ""

msgctxt "button"
msgid "Quit the game now?\\nUnsaved progress is lost."
msgstr ""

msgid "MENU_TITLE"
msgstr "メインメニュー"

msgid "{0} apple"
msgid_plural "{0} apples"
msgstr[0] ""
msgstr[1] ""
'''

CSV = "keys,ja,id\nGREETING,\"こんにちは, 旅人\",\nBYE,さようなら,\nEMPTY,,\n"

JSON_KV = json.dumps({"ui": {"title": "冒険の書", "start": "Start", "icon": "img/icon.png", "id": "ui_main"},
                      "dialog": ["はじめまして。", "Hello {name}, welcome!"], "volume": 0.5}, ensure_ascii=False,
                     indent=2)

INI = "; komentar\n[UI]\ntitle = \"冒険の書\"\nfont = fonts/main.ttf\nok=はい\nscale=1.5\n"


def make_neutral(root: str, ini_encoding: str = "shift_jis") -> None:
    write(os.path.join(root, "lang", "game.po"), PO)
    write(os.path.join(root, "lang", "strings.csv"), CSV)
    write(os.path.join(root, "lang", "ui.json"), JSON_KV)
    write(os.path.join(root, "config", "texts.ini"), INI, ini_encoding)


# ---------------------------------------------------------------- arsip
def make_rpa(path: str, files: dict[str, bytes], version: str = "3.0", key: int = 0xDEADBEEF) -> str:
    body = io.BytesIO()
    hdr_len = 34 if version == "3.0" else 25
    body.write(b"\0" * hdr_len)
    idx = {}
    for name, data in files.items():
        off = body.tell()
        body.write(data)
        k = key if version == "3.0" else 0
        idx[name.encode("utf-8")] = [(off ^ k, len(data) ^ k, b"")]
    index_off = body.tell()
    body.write(zlib.compress(pickle.dumps(idx, protocol=2)))
    raw = bytearray(body.getvalue())
    if version == "3.0":
        head = f"RPA-3.0 {index_off:016x} {key:08x}\n".encode()
    else:
        head = f"RPA-2.0 {index_off:016x}\n".encode()
    assert len(head) == hdr_len, (len(head), hdr_len)
    raw[:hdr_len] = head
    return write(path, bytes(raw))


XP3_MAGIC = b"XP3\r\n \n\x1a\x8b\x67\x01"


def make_xp3(path: str, files: dict[str, bytes], protect: bool = False, corrupt_adler: bool = False,
             extra_chunk: bytes | None = None, compress: bool = True) -> str:
    out = bytearray(XP3_MAGIC + b"\0" * 8)
    index = bytearray()
    for name, data in files.items():
        stored = zlib.compress(data) if compress else data
        off = len(out)
        out += stored
        nm = name.encode("utf-16-le")
        info = struct.pack("<IQQH", 0x80000000 if protect else 0, len(data), len(stored), len(name)) + nm
        segm = struct.pack("<IQQQ", 1 if compress else 0, off, len(data), len(stored))
        adler = (zlib.adler32(data) ^ (1 if corrupt_adler else 0)) & 0xFFFFFFFF
        adlr = struct.pack("<I", adler)
        body = (b"info" + struct.pack("<Q", len(info)) + info + b"segm" + struct.pack("<Q", len(segm)) + segm
                + b"adlr" + struct.pack("<Q", len(adlr)) + adlr)
        index += b"File" + struct.pack("<Q", len(body)) + body
    if extra_chunk:
        index = bytearray(extra_chunk + struct.pack("<Q", 4) + b"\0\0\0\0") + index
    idx_off = len(out)
    comp = zlib.compress(bytes(index))
    out += b"\x01" + struct.pack("<QQ", len(comp), len(index)) + comp
    out[11:19] = struct.pack("<Q", idx_off)
    return write(path, bytes(out))


def make_pck(path: str, files: dict[str, bytes], version: int = 2, dir_encrypted: bool = False,
             file_encrypted: bool = False, embed_prefix: bytes = b"") -> str:
    names = [("res://" + n).encode() for n in files]
    entry_size = sum(4 + len(n) + 8 + 8 + 16 + (4 if version >= 2 else 0) for n in names)
    head_size = 4 + 16 + (12 if version >= 2 else 0) + 64 + 4
    data_start = head_size + entry_size
    out = bytearray(b"GDPC" + struct.pack("<4I", version, 4 if version >= 2 else 3, 2, 0))
    if version >= 2:
        out += struct.pack("<IQ", (1 if dir_encrypted else 0) | 2, data_start)   # bit1: base relatif
    out += b"\0" * 64 + struct.pack("<I", len(files))
    blob, rel = bytearray(), 0
    for n, (name, data) in zip(names, files.items()):
        off = rel if version >= 2 else len(embed_prefix) + data_start + rel
        out += struct.pack("<I", len(n)) + n + struct.pack("<QQ", off, len(data)) + b"\0" * 16
        if version >= 2:
            out += struct.pack("<I", 1 if file_encrypted else 0)
        blob += data
        rel += len(data)
    assert len(out) == data_start
    out += blob
    if embed_prefix:
        full = embed_prefix + bytes(out) + struct.pack("<Q", len(out)) + b"GDPC"
        return write(path, full)
    return write(path, bytes(out))


def make_asar(path: str, files: dict[str, bytes], broken_header: bool = False) -> str:
    tree: dict = {"files": {}}
    blob, off = bytearray(), 0
    for name, data in files.items():
        node = tree
        parts = name.split("/")
        for p in parts[:-1]:
            node = node["files"].setdefault(p, {"files": {}})
        node["files"][parts[-1]] = {"size": len(data), "offset": str(off)}
        blob += data
        off += len(data)
    js = json.dumps(tree).encode() if not broken_header else b"\x8f\x01garbage-not-json"
    jlen = len(js)
    padded = js + b"\0" * ((4 - jlen % 4) % 4)
    head = struct.pack("<4I", 4, len(padded) + 8, len(padded) + 4, jlen)
    return write(path, head + padded + bytes(blob))


def make_zip(path: str, files: dict[str, bytes]) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in files.items():
            z.writestr(n, d)
    return path


def mark_zip_encrypted(path: str) -> None:
    """Pasang bit enkripsi (flag bit 0) pada semua entri: meniru ZIP bersandi tanpa membuatnya sungguhan."""
    b = bytearray(open(path, "rb").read())
    for sig, flag_off in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        i = b.find(sig)
        while i >= 0:
            fl = struct.unpack_from("<H", b, i + flag_off)[0] | 1
            struct.pack_into("<H", b, i + flag_off, fl)
            i = b.find(sig, i + 4)
    open(path, "wb").write(bytes(b))


# ---------------------------------------------------------------- GameMaker
def make_gamemaker(path: str, strings: list[str], name: str = "UjiGame") -> str:
    """FORM { GEN8, STRG } minimal."""
    all_strings = [name] + strings
    gen8_size = 0x3C
    form_head = 8
    gen8_at = form_head + 8
    strg_at = gen8_at + gen8_size + 8
    count = len(all_strings)
    table_size = 4 + 4 * count
    pos = strg_at + table_size
    ptrs, blob = [], bytearray()
    for s in all_strings:
        b = s.encode("utf-8")
        ptrs.append(pos + len(blob))
        blob += struct.pack("<I", len(b)) + b + b"\0"
        while len(blob) % 4:
            blob += b"\0"
    strg = struct.pack("<I", count) + b"".join(struct.pack("<I", p) for p in ptrs) + bytes(blob)
    name_ptr = ptrs[0] + 4
    gen8 = bytearray(gen8_size)
    gen8[0], gen8[1] = 1, 17
    struct.pack_into("<I", gen8, 4, name_ptr)
    struct.pack_into("<I", gen8, 20, 4242)
    struct.pack_into("<I", gen8, 40, name_ptr)
    struct.pack_into("<4I", gen8, 44, 1, 2, 3, 4)
    chunks = b"GEN8" + struct.pack("<I", gen8_size) + bytes(gen8) + b"STRG" + struct.pack("<I", len(strg)) + strg
    return write(path, b"FORM" + struct.pack("<I", len(chunks)) + chunks)


def make_unityfs_header(revision: str, flags: int) -> bytes:
    return (b"UnityFS\0" + (6).to_bytes(4, "big") + b"5.x.x\0" + revision.encode() + b"\0" + (1000).to_bytes(8, "big")
            + (10).to_bytes(4, "big") + (10).to_bytes(4, "big") + flags.to_bytes(4, "big") + b"\0" * 64)


# ---------------------------------------------------------------- text_clean: fixture per engine
KS = """; komentar
*start
[chara_new name="akane" storage="chara/akane.png" jname="あかね"]
#akane
こんにちは。[l][r]
今日は[ruby text="てんき"]天気がいいね。[p]
#ナレーター
物語が始まる。[p]
@jump target=*next
[iscript]
f.flag = "コード";
[endscript]
[glink text="はい" target="*yes"]
[glink text="いいえ" target="*no"]
[cm]
"""

TSCN = '''[gd_scene load_steps=3 format=3 uid="uid://b8k2x"]

[ext_resource type="Script" path="res://ui/menu.gd" id="1_abc"]

[node name="Menu" type="Control"]
script = ExtResource("1_abc")

[node name="Title" type="Label" parent="."]
text = "冒険の始まり"
theme_type_variation = &"HeaderLarge"

[node name="Start" type="Button" parent="."]
text = "Start Game"
tooltip_text = "Begin a [b]new[/b] adventure"
icon_path = "res://icons/start.png"

[node name="Note" type="Label" parent="."]
text = "Line one
Line \\"two\\""
'''

UNITY_PREFAB = """%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!1 &100
GameObject:
  m_Name: StartButtonLabel
  m_TagString: Untagged
--- !u!114 &200
MonoBehaviour:
  m_Script: {fileID: 11500000, guid: f4688fdb7df04437aeb418b961361dc5, type: 3}
  m_Name: 
  m_text: "\\u30B9\\u30BF\\u30FC\\u30C8 <color=#ff0000>\\u30B2\\u30FC\\u30E0</color>"
  m_fontSize: 36
--- !u!114 &300
MonoBehaviour:
  m_Text: 'It''s a <b>long</b> road
    ahead.'
  m_Caption: Options
  m_Placeholder: Assets/UI/placeholder.asset
"""

GM_STRINGS = """obj_player
spr_enemy_idle
Hello, traveler! Welcome to the village.
scr_text_intro
Do you want to save?
gml_Object_obj_ctrl_Step_0
#define FOO 1
http://example.com/api
こんにちは
x
"""


def make_text_clean_games(root: str) -> dict[str, str]:
    paths = {}
    paths["ks"] = write(os.path.join(root, "tyrano", "data", "scenario", "first.ks"), KS)
    os.makedirs(os.path.join(root, "tyrano", "tyrano"), exist_ok=True)
    paths["tscn"] = write(os.path.join(root, "godot", "ui", "menu.tscn"), TSCN)
    write(os.path.join(root, "godot", "project.godot"), "config_version=5\n")
    paths["prefab"] = write(os.path.join(root, "unity", "Assets", "UI", "Menu.prefab"), UNITY_PREFAB)
    paths["gm"] = write(os.path.join(root, "gm", "strings.txt"), GM_STRINGS)
    return paths
