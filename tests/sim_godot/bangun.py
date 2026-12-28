"""Pembuat game Godot untuk simulasi: proyek (scene, resource, skrip, tabel terjemahan) diekspor jadi .pck oleh Godot asli (3.5-4.7), dan
sesudah Inject dijalankan lagi oleh Godot asli untuk mendata teks yang benar-benar dimuat game."""
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile

GD = os.environ.get("SIM_GODOT", "/home/claude/alat/gd")
CACHE = os.environ.get("SIM_CACHE_GD", "/tmp/sim_godot_cache")


def biner(v):
    c = sorted(glob.glob(os.path.join(GD, v + "*", "Godot_v*")))
    c = [x for x in c if os.path.isfile(x) and os.access(x, os.X_OK)]
    return c[0] if c else ("/usr/bin/godot3-server" if v == "3.5" and os.path.exists("/usr/bin/godot3-server") else None)


SIAP = bool(biner("4.3"))


class T(str):
    """Teks yang tampil ke pemain."""


class K(str):
    """String teknis: tidak boleh diambil."""


class N(str):
    """Boleh diambil, tidak dihitung."""


def q(v):
    """Nilai -> tulisan di .tscn/.tres/.gd"""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if isinstance(v, dict):
        return "{" + ", ".join(f"{q(k)}: {q(x)}" for k, x in v.items()) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(q(x) for x in v) + "]"
    raise TypeError(type(v))


DUMP4 = '''extends Node
func _ready():
	if OS.get_environment("SIM_DUMP") == "":
		return
	var out = []
	var daf = JSON.parse_string(FileAccess.get_file_as_string("res://sim_daftar.json"))
	for p in daf["muat"]:
		if p.get_extension() in ["json", "csv", "tsv", "txt", "dtl", "dialogue", "dlg", "yarn", "cfg", "xml", "ini", "po"]:
			out.append([FileAccess.get_file_as_string(p), p])
			continue
		var r = load(p)
		if r == null:
			out.append(["GAGAL", p])
			continue
		if r is PackedScene:
			var n = r.instantiate()
			_node(n, p, out)
			n.free()
		elif r is Script:
			var o = r.new()
			if o.has_method("semua_teks"):
				_nilai(o.semua_teks(), p, out)
			if o is Node:
				o.free()
		else:
			_obj(r, p, out)
	for l in daf["bahasa"]:
		TranslationServer.set_locale(l)
		for k in daf["kunci"]:
			out.append([TranslationServer.translate(k), l])
	var f = FileAccess.open(OS.get_environment("SIM_DUMP"), FileAccess.WRITE)
	f.store_string(JSON.stringify(out))
	f.close()
	get_tree().quit()
func _obj(o, p, out):
	for q in o.get_property_list():
		_nilai(o.get(q.name), p + ":" + q.name, out)
func _node(n, p, out):
	_obj(n, p + "/" + str(n.name), out)
	if n is OptionButton or n is PopupMenu or n is ItemList:
		for i in n.get_item_count():
			out.append([n.get_item_text(i), p])
	for c in n.get_children():
		_node(c, p, out)
func _nilai(v, p, out):
	if v is String:
		if v != "":
			out.append([v, p])
	elif v is Array or v is PackedStringArray:
		for x in v:
			_nilai(x, p, out)
	elif v is Dictionary:
		for k in v:
			_nilai(k, p + "{k}", out)
			_nilai(v[k], p, out)
	elif v is Resource and not (v is Script) and p.length() < 200:
		_obj(v, p, out)
'''
DUMP3 = DUMP4.replace('JSON.parse_string(FileAccess.get_file_as_string("res://sim_daftar.json"))', '_json("res://sim_daftar.json")').replace(
    "FileAccess.get_file_as_string(p)", "_isi(p)").replace("instantiate()", "instance()").replace("PackedStringArray", "PoolStringArray").replace(
    '''	var f = FileAccess.open(OS.get_environment("SIM_DUMP"), FileAccess.WRITE)
	f.store_string(JSON.stringify(out))''', '''	var f = File.new()
	f.open(OS.get_environment("SIM_DUMP"), File.WRITE)
	f.store_string(JSON.print(out))''') + '''func _json(p):
	var f = File.new()
	f.open(p, File.READ)
	var s = f.get_as_text()
	f.close()
	return JSON.parse(s).result
func _isi(p):
	var f = File.new()
	f.open(p, File.READ)
	var s = f.get_as_text()
	f.close()
	return s
'''
DUMP3 = DUMP3.replace("n is ItemList", "false").replace("n is OptionButton or n is PopupMenu", "n is OptionButton or n is PopupMenu")


def isi_pck(p):
    """Pembaca PCK sendiri (v1-v4) untuk memeriksa isi lain tidak berubah: {nama: (bytes, md5 tercatat, flag)}"""
    import struct
    b = open(p, "rb").read()
    a = 0
    if b[:4] != b"GDPC":
        a = len(b) - 12 - struct.unpack("<Q", b[-12:-4])[0]
        assert b[-4:] == b"GDPC" and b[a:a + 4] == b"GDPC", "ekor PCK salah"
    v = struct.unpack_from("<I", b, a + 4)[0]
    i, dasar, fl = a + 20, 0, 0
    if v >= 2:
        fl, dasar = struct.unpack_from("<IQ", b, i)
        i += 12
        if v >= 3 or fl & 2:
            dasar += a
    if v >= 3:
        i = a + struct.unpack_from("<Q", b, i)[0]
    else:
        i += 64
    if fl & 1:
        return {}
    n = struct.unpack_from("<I", b, i)[0]
    i += 4
    out = {}
    for _ in range(n):
        k = struct.unpack_from("<I", b, i)[0]
        nm = b[i + 4:i + 4 + k].rstrip(b"\0").decode()
        i += 4 + k
        o, u = struct.unpack_from("<QQ", b, i)
        if v >= 3 and fl & 4:
            isi = open(os.path.join(os.path.dirname(p), *nm.replace("res://", "").split("/")), "rb").read()
            assert len(isi) == u, "ukuran di sparsepck salah: " + nm
            out[nm.replace("res://", "")] = (isi, b[i + 16:i + 32], struct.unpack_from("<I", b, i + 32)[0])
            i += 36
            continue
        out[nm.replace("res://", "")] = (b[dasar + o:dasar + o + u], b[i + 16:i + 32], struct.unpack_from("<I", b, i + 32)[0] if v >= 2 else 0)
        i += 36 if v >= 2 else 32
    return out


def renggang(pck, g):
    """PCK biasa -> bentuk Android 4.5+: assets.sparsepck berisi daftar saja, isinya file lepas di sebelahnya."""
    import struct
    isi = isi_pck(pck)
    b = open(pck, "rb").read()
    kep = b[:20] + struct.pack("<IQQ", 6, 0, 104) + bytes(64)
    d = struct.pack("<I", len(isi))
    for k, (v, md5, fl) in isi.items():
        p = os.path.join(g, *k.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(v)
        nm = k.encode() + bytes(-len(k.encode()) % 4)
        d += struct.pack("<I", len(nm)) + nm + struct.pack("<QQ", 0, len(v)) + md5 + struct.pack("<I", fl)
    open(os.path.join(g, "assets.sparsepck"), "wb").write(kep + d)


def geser_pck(b, geser):
    """PCK berdiri sendiri <-> tertanam, seperti yang ditulis Godot: v1 memakai posisi mutlak di file, v2 memakai flag dasar relatif."""
    import struct
    v = struct.unpack_from("<I", b, 4)[0]
    b = bytearray(b)
    if v == 2:
        struct.pack_into("<I", b, 20, struct.unpack_from("<I", b, 20)[0] | 2)
    if v == 1:
        i, n = 88, struct.unpack_from("<I", b, 84)[0]
        for _ in range(n):
            i += 4 + struct.unpack_from("<I", b, i)[0]
            struct.pack_into("<Q", b, i, struct.unpack_from("<Q", b, i)[0] + geser)
            i += 32
    return bytes(b)


class Game:
    def __init__(self, versi="4.3", skrip_mode=2):
        self.versi, self.mode, self.g4 = versi, skrip_mode, versi.startswith("4")
        self.berkas, self.benar, self.salah, self.netral = {}, [], [], []
        self.muat, self.csv, self.kunci, self.bahasa, self.saring = [], [], [], [], ""
        self.enk = None

    def _catat(self, v):
        if isinstance(v, T):
            self.benar.append(str(v))
        elif isinstance(v, K):
            self.salah.append(str(v))
        elif isinstance(v, N):
            self.netral.append(str(v))
        elif isinstance(v, dict):
            for x in v.values():
                self._catat(x)
        elif isinstance(v, (list, tuple)):
            for x in v:
                self._catat(x)

    def scene(self, nama, node, skrip=()):
        """node: [(nama, tipe, induk, {prop: nilai}, skrip|None)] ; induk None = akar"""
        ext = list(dict.fromkeys(n[4] for n in node if len(n) > 4 and n[4]))
        fmt = 3 if self.g4 else 2
        b = [f"[gd_scene load_steps={len(ext) + 1} format={fmt}]\n"]
        for i, s in enumerate(ext):
            b.append(f'[ext_resource type="Script" path="res://{s}" id="{i + 1}"]' if self.g4 else f'[ext_resource path="res://{s}" type="Script" id={i + 1}]')
        for n in node:
            nm, tp, ind, pr = n[:4]
            b.append(f'\n[node name="{nm}" type="{tp}"' + (f' parent="{ind}"' if ind is not None else "") + "]")
            if len(n) > 4 and n[4]:
                i = ext.index(n[4]) + 1
                b.append(f'script = ExtResource("{i}")' if self.g4 else f"script = ExtResource( {i} )")
            for k, v in pr.items():
                self._catat(v)
                b.append(f"{k} = {q(v)}")
        self.berkas[nama] = "\n".join(b) + "\n"
        self.muat.append("res://" + nama)

    def res(self, nama, skrip, sub=(), **pr):
        """Resource berskrip. sub: [(skrip, {prop})] jadi SubResource yang dirujuk lewat nilai '@0', '@1'..."""
        ext = list(dict.fromkeys([skrip] + [s for s, _ in sub]))
        g4 = self.g4
        b = [f'[gd_resource type="Resource" load_steps={len(ext) + len(sub) + 1} format={3 if g4 else 2}]\n']
        for i, s in enumerate(ext):
            b.append(f'[ext_resource type="Script" path="res://{s}" id="{i + 1}"]' if g4 else f'[ext_resource path="res://{s}" type="Script" id={i + 1}]')

        def isi(s, p):
            i = ext.index(s) + 1
            o = [f'script = ExtResource("{i}")' if g4 else f"script = ExtResource( {i} )"]
            for k, v in p.items():
                self._catat(v)
                t = q(v)
                t = re.sub(r'"@(\d+)"', (lambda m: f'SubResource("{int(m.group(1)) + 1}")') if g4 else (lambda m: f"SubResource( {int(m.group(1)) + 1} )"), t)
                o.append(f"{k} = {t}")
            return o
        for i, (s, p) in enumerate(sub):
            b += [f'\n[sub_resource type="Resource" id="{i + 1}"]' if g4 else f'\n[sub_resource type="Resource" id={i + 1}]'] + isi(s, p)
        b += ["\n[resource]"] + isi(skrip, pr)
        self.berkas[nama] = "\n".join(b) + "\n"
        self.muat.append("res://" + nama)

    def gd(self, nama, isi, benar=(), salah=(), muat=False):
        if self.g4:
            isi = re.sub(r"(?m)^export\((\w+)\) ", "@export ", isi)
            isi = re.sub(r"(?m)^export ", "@export ", isi)
            isi = isi.replace("onready var", "@onready var").replace("PoolStringArray", "PackedStringArray")
        self.berkas[nama] = isi
        self.benar += [str(x) for x in benar]
        self.salah += [str(x) for x in salah]
        if muat:
            self.muat.append("res://" + nama)

    def file(self, nama, isi, benar=(), salah=()):
        self.berkas[nama] = isi
        self.muat.append("res://" + nama)
        self.benar += [str(x) for x in benar]
        self.salah += [str(x) for x in salah]

    def tabel(self, nama, bahasa, baris):
        """CSV terjemahan bawaan. baris: {kunci: [teks per bahasa]}; bahasa pertama yang diterjemahkan."""
        self.berkas[nama] = "keys," + ",".join(bahasa) + "\n" + "".join(k + "," + ",".join('"' + x.replace('"', '""') + '"' for x in v) + "\n" for k, v in baris.items())
        self.csv += [(nama, b) for b in bahasa]
        self.kunci += list(baris)
        self.bahasa = bahasa

    def po(self, nama, bahasa, isi, benar=False):
        self.berkas[nama] = 'msgid ""\nmsgstr ""\n"Language: ' + bahasa + '\\n"\n"Content-Type: text/plain; charset=UTF-8\\n"\n\n' + "\n".join(f"#: res://a.gd:{i}\nmsgid {q(k)}\nmsgstr {q(v)}\n" for i, (k, v) in enumerate(isi.items()))
        if benar:
            self.benar += [str(x) for x in isi.values()]
            self.kunci += list(isi)
            self.bahasa = [bahasa]
        else:
            self.netral += [str(x) for x in list(isi) + list(isi.values())]
        self.daftar_po = getattr(self, "daftar_po", []) + [nama]

    def bangun(self, g, bentuk="pck", nama="Kota", sub="", eks=".pck"):
        os.makedirs(g, exist_ok=True)
        pck = self.ekspor()
        if bentuk == "exe":
            with open(pck, "rb") as f:
                b = f.read()
            kepala = b"MZ" + bytes(4094)
            b = geser_pck(b, len(kepala))
            isi = kepala + b
            isi += bytes(-(len(b) + 12) % 8)
            open(os.path.join(g, nama + ".exe"), "wb").write(isi + (len(isi) - len(kepala)).to_bytes(8, "little") + b"GDPC")
        elif bentuk == "zip":
            import zipfile
            zipfile.ZipFile(self.ekspor("zip")).extractall(os.path.join(g))
        elif bentuk == "sparse":
            renggang(pck, g)
            eks = self.eks = ".sparsepck"
            nama = "assets"
        else:
            os.makedirs(os.path.join(g, sub), exist_ok=True)
            self.eks = eks
            shutil.copy(pck, os.path.join(g, sub, nama + eks))
            open(os.path.join(g, nama + ".exe"), "wb").write(b"MZ" + bytes(64))
        self.bentuk, self.nama, self.folder = bentuk, nama, sub

    def ekspor(self, eks="pck"):
        b = dict(self.berkas)
        b["sim_dump.gd"] = DUMP4 if self.g4 else DUMP3
        b["sim_daftar.json"] = json.dumps({"muat": self.muat, "bahasa": self.bahasa[:1], "kunci": self.kunci})
        b["sim_main.tscn"] = f'[gd_scene load_steps=2 format={3 if self.g4 else 2}]\n\n' + ('[ext_resource type="Script" path="res://sim_dump.gd" id="1"]' if self.g4 else '[ext_resource path="res://sim_dump.gd" type="Script" id=1]') + \
            '\n\n[node name="Main" type="Node"]\nscript = ExtResource(' + ('"1"' if self.g4 else " 1 ") + ")\n"
        tr = [f'res://{n[:-4]}.{x}.translation' for n, x in self.csv] + ["res://" + x for x in getattr(self, "daftar_po", ())]
        loc = (("[internationalization]\n\nlocale/translations=" if self.g4 else "[locale]\n\ntranslations=") + ("PackedStringArray(" if self.g4 else "PoolStringArray( ") + ", ".join(q(x) for x in tr) + (")" if self.g4 else " )") + "\n") if tr else ""
        b["project.godot"] = f"; Engine configuration file.\nconfig_version={5 if self.g4 else 4}\n\n[application]\n\nconfig/name=\"Kota Lama\"\nrun/main_scene=\"res://sim_main.tscn\"\n\n{loc}"
        enk = ""
        if self.enk:
            enk = 'encryption_include_filters="*"\nencryption_exclude_filters=""\nencrypt_pck=true\nencrypt_directory=' + ("true" if self.enk == "dir" else "false") + "\n"
            if self.enk == "json":
                enk = enk.replace('filters="*"', 'filters="*.json"')
        b["export_presets.cfg"] = f'[preset.0]\n\nname="L"\nplatform="Linux/X11"\nrunnable=true\ndedicated_server=false\ncustom_features=""\nexport_filter="all_resources"\ninclude_filter="*.json,*.txt,*.csv,*.xml,*.dlg,*.dialogue,*.dtl,*.yarn,*.po,*.ini,*.cfg,*.lang,*.tsv{self.saring}"\nexclude_filter=""\nexport_path=""\n{enk}' \
            f'script_export_mode={self.mode}\nscript_encryption_key="{"a1" * 32 if self.enk else ""}"\n\n[preset.0.options]\n\ntexture_format/bptc=true\n'
        if self.versi in ("4.0", "4.1", "4.2", "4.3") or self.g4:
            b["export_presets.cfg"] = b["export_presets.cfg"].replace('"Linux/X11"', '"Linux/X11"' if self.versi in ("4.0", "4.1", "4.2") else '"Linux"')
        h = hashlib.sha1(json.dumps([self.versi, sorted(b.items()), eks]).encode()).hexdigest()[:20]
        out = os.path.join(CACHE, h + "." + eks)
        if os.path.exists(out):
            return out
        os.makedirs(CACHE, exist_ok=True)
        with tempfile.TemporaryDirectory() as td:
            pj, hm = os.path.join(td, "p"), os.path.join(td, "h")
            os.makedirs(hm)
            for k, v in b.items():
                p = os.path.join(pj, *k.split("/"))
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "wb").write(v if isinstance(v, bytes) else v.encode("utf-8"))
            env = dict(os.environ, HOME=hm, XDG_DATA_HOME=hm, XDG_CONFIG_HOME=hm, XDG_CACHE_HOME=hm, GODOT_SCRIPT_ENCRYPTION_KEY="a1" * 32 if self.enk else "")
            tmp = os.path.join(td, "o." + eks)
            bn = biner(self.versi)
            log = ""
            if self.g4:
                r = subprocess.run([bn, "--headless", "--path", pj, "--editor", "--quit"], capture_output=True, text=True, env=env, timeout=100)
                log += r.stdout + r.stderr
            arg = ["--headless"] if self.g4 else []
            r = subprocess.run([bn, *arg, "--path", pj, "--export-pack", "L", tmp], capture_output=True, text=True, env=env, timeout=100)
            log += r.stdout + r.stderr
            if not os.path.exists(tmp):
                raise RuntimeError("ekspor Godot gagal: " + log[-1500:])
            if re.search(r"SCRIPT ERROR|Parse Error", log):
                raise RuntimeError("skrip simulasi salah: " + "\n".join(x for x in log.split("\n") if "rror" in x)[:900])
            shutil.move(tmp, out + f".{os.getpid()}")
            os.replace(out + f".{os.getpid()}", out)
        return out

    def jalur(self, g):
        return os.path.join(g, self.nama + ".exe") if self.bentuk == "exe" else os.path.join(g, self.folder, self.nama + getattr(self, "eks", ".pck"))

    def jalankan(self, g):
        """Jalankan game (yang sudah di-Inject) dengan Godot asli -> [(teks, asal)] yang dimuat game."""
        p = self.jalur(g)
        with tempfile.TemporaryDirectory() as td:
            if self.bentuk == "exe":                       # ambil pck yang tertanam
                b = open(p, "rb").read()
                n = int.from_bytes(b[-12:-4], "little")
                p = os.path.join(td, "x.pck")
                open(p, "wb").write(geser_pck(b[len(b) - 12 - n:len(b) - 12], n + 12 - len(b)))
            o = os.path.join(td, "o.json")
            env = dict(os.environ, HOME=td, XDG_DATA_HOME=td, XDG_CONFIG_HOME=td, XDG_CACHE_HOME=td, SIM_DUMP=o)
            arg = ["--headless"] if self.g4 else []
            aw = ["--main-pack", p] if self.bentuk != "zip" else ["--path", g]
            r = subprocess.run([biner(self.versi), *arg, *aw], capture_output=True, text=True, env=env, timeout=60, cwd=td)
            if not os.path.exists(o):
                raise RuntimeError("game tidak jalan: " + (r.stdout + r.stderr)[-700:])
            return json.load(open(o)), r.stdout + r.stderr
