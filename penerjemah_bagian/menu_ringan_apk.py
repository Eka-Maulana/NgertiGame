# Bagian dari penerjemah.py (menu_ringan_apk). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# APK dari game PC (RPG Maker MV/MZ, TyranoScript): MENU GAME opsional di dalam game (dulu "menu ringan" dan
# "menu cheat" terpisah; sejak 1.3.7 satu menu). Isinya: buka galeri, tambah gold, tampilan FPS, batas FPS, cheat
# (MV/MZ, bila apk_cheat: god mode, tembus tembok, pulihkan party, +10 level) dan pintasan Atur kontroler.
# Tersembunyi di balik tombol kecil berlogo NgertiGame (atau ketuk 3 jari), mati secara bawaan (pengaturan apk_menu_ringan; apk_cheat
# ikut menyalakan menu). Tidak bergantung pada gamepad virtual.
#   - MV/MZ: galeri = switch yang namanya menunjuk galeri/CG/回想 di data/System.json (atau nomor switch manual);
#            gold = $gameParty.gainGold; batas FPS: MZ lewat PIXI ticker.maxFPS, MV lewat SceneManager.requestUpdate.
#   - TyranoScript: galeri CG = nilai yang ditulis tag [cg] milik engine game itu sendiri (dibaca dari tyrano/*.js),
#            untuk semua gambar yang muncul di tag [cg storage=...] skenario. Tidak ada gold & batas FPS.
# ==========================================================

# Nama switch yang dianggap penanda galeri. Sengaja sempit: switch cerita yang ikut menyala bisa merusak alur.
POLA_SWITCH_GALERI = re.compile(
    r"回想|ギャラリー|鑑賞|おまけ|アルバム|シーン(?:解放|開放|回想)|ｃｇ|(?<![a-z0-9])cg(?![a-z])|"
    r"gallery|galeri|recollect|replay|album|memor(?:y|ies)[ _-]?(?:room|mode)|scene[ _-]?(?:unlock|open|gallery)|"
    r"h[ _-]?scene", re.I)
BATAS_SWITCH_GALERI = 2000
FPS_PILIHAN = (0, 60, 30)               # 0 = ikut layar


def urai_nomor_switch(teks, maks=BATAS_SWITCH_GALERI):
    """'21-40, 55' -> [21, ..., 40, 55]. Nomor < 1 atau > 9999 dan sisa setelah 'maks' nomor diabaikan."""
    hasil = []
    for bagian in re.split(r"[,\s;]+", str(teks or "").strip()):
        m = re.fullmatch(r"(\d{1,4})(?:-(\d{1,4}))?", bagian)
        if not m:
            continue
        a = int(m.group(1))
        b = int(m.group(2) or a)
        if a > b:
            a, b = b, a
        for i in range(max(1, a), min(b, 9999) + 1):
            if i not in hasil:
                hasil.append(i)
            if len(hasil) >= maks:
                return hasil
    return hasil


def _cari_jalur(root, *bagian):
    """Berkas/folder di bawah root tanpa peduli huruf besar-kecil per segmen."""
    p = root
    for b in bagian:
        p = ci(p, b) if p else None
    return p


def switch_galeri_mv(root):
    """data/System.json -> [(nomor, nama)] switch yang namanya cocok POLA_SWITCH_GALERI."""
    p = _cari_jalur(root, "data", "System.json")
    if not p or not os.path.isfile(p):
        return []
    try:
        with open(p, "r", encoding="utf-8-sig") as f:
            nama = json.load(f).get("switches") or []
    except (OSError, ValueError, AttributeError):
        return []
    hasil = []
    for i, n in enumerate(nama):
        if i and isinstance(n, str) and n.strip() and POLA_SWITCH_GALERI.search(n):
            hasil.append((i, n.strip()))
    return hasil[:BATAS_SWITCH_GALERI]


# Plugin galeri MV/MZ (galeri CG/回想 di layar judul) biasanya membuka gambar dari switch yang ditulis di parameternya
# (mis. "Switch ID": "12", daftar struct berisi switch), atau di dalam berkas plugin (RecollectionMode: switch_id: 12).
_RE_KUNCI_SWITCH = re.compile(r"switch|スイッチ|^sw(?:_?id)?$|_sw$|sw_?id", re.I)
_RE_KUNCI_BUKAN = re.compile(r"hide|hidden|disable|非表示|無効|禁止|(?<!un)lock(?!ed)|off\b|menu|command|title|visible|show", re.I)
_RE_SWITCH_DI_JS = re.compile(r"""["']?switch_?id["']?\s*:\s*["']?(\d{1,4})(?!\d)""", re.I)


def _nomor_switch_param(nilai, kunci_switch, hasil, dalam=0):
    if dalam > 6 or len(hasil) >= BATAS_SWITCH_GALERI:
        return
    if isinstance(nilai, str):
        t = nilai.strip()
        if t[:1] in "[{":
            try:
                _nomor_switch_param(json.loads(t), kunci_switch, hasil, dalam + 1)
            except ValueError:
                pass
            return
        if kunci_switch and re.fullmatch(r"\d{1,4}", t) and 0 < int(t) <= 9999 and int(t) not in hasil:
            hasil.append(int(t))
    elif isinstance(nilai, (int, float)) and not isinstance(nilai, bool):
        if kunci_switch and 0 < int(nilai) <= 9999 and int(nilai) == nilai and int(nilai) not in hasil:
            hasil.append(int(nilai))
    elif isinstance(nilai, list):
        for v in nilai:
            _nomor_switch_param(v, kunci_switch, hasil, dalam + 1)
    elif isinstance(nilai, dict):
        for k, v in nilai.items():
            k = str(k)
            if _RE_KUNCI_BUKAN.search(k):
                continue
            _nomor_switch_param(v, kunci_switch or bool(_RE_KUNCI_SWITCH.search(k)), hasil, dalam + 1)


def daftar_plugin_mv(root):
    """js/plugins.js -> daftar plugin aktif [{name, status, description, parameters}]."""
    p = _cari_jalur(root, "js", "plugins.js")
    if not p or not os.path.isfile(p):
        return []
    try:
        with open(p, "rb") as f:
            t = f.read().decode("utf-8-sig", "replace")
        a, b = t.find("["), t.rfind("]")
        data = json.loads(t[a:b + 1]) if 0 <= a < b else []
    except (OSError, ValueError):
        return []
    return [x for x in data if isinstance(x, dict) and x.get("status") and isinstance(x.get("name"), str)]


def switch_galeri_plugin_mv(root):
    """Switch galeri dari plugin galeri MV/MZ yang aktif. -> ([nomor], [nama plugin])."""
    nomor, nama = [], []
    for pl in daftar_plugin_mv(root):
        n, d = pl["name"], str(pl.get("description") or "")
        if not (POLA_SWITCH_GALERI.search(n) or POLA_SWITCH_GALERI.search(d)):
            continue
        awal = len(nomor)
        _nomor_switch_param(pl.get("parameters") or {}, False, nomor)
        f = _cari_jalur(root, "js", "plugins", n + ".js") if "/" not in n and "\\" not in n else None
        if f and os.path.isfile(f) and os.path.getsize(f) <= 2 * 1048576:
            try:
                with open(f, "rb") as fh:
                    isi = fh.read().decode("utf-8", "replace")
            except OSError:
                isi = ""
            for m in _RE_SWITCH_DI_JS.finditer(isi):
                i = int(m.group(1))
                if 0 < i <= 9999 and i not in nomor:
                    nomor.append(i)
        if len(nomor) > awal:
            nama.append(n)
        if len(nomor) >= BATAS_SWITCH_GALERI:
            break
    return nomor[:BATAS_SWITCH_GALERI], nama


_RE_TAG_CG = re.compile(r"""(?:\[|^[ \t]*@)[ \t]*cg[ \t]+[^\]\n]*?storage[ \t]*=[ \t]*(?:"([^"\n]+)"|'([^'\n]+)'|([^\s\]"']+))""",
                        re.I | re.M)
# Kode tag [cg] di engine TyranoScript: this.kag.variable.sf.<wadah>[pm.storage] = <nilai>;
_RE_TYRANO_CG_JS = re.compile(r"""variable\.sf\.([A-Za-z_$][\w$]*)\[\s*pm\.storage\s*\]\s*=\s*("[^"\\\n]{0,20}"|'[^'\\\n]{0,20}'|true|1)""")


def cg_tyrano(root):
    """-> {"var": wadah sf, "nilai": nilai 'sudah dilihat', "cg": [storage]} atau None bila tidak bisa dipastikan.
    Wadah & nilai dibaca dari kode engine yang ikut di game (bukan tebakan), daftar gambar dari tag [cg] skenario."""
    wadah = None
    dir_js = _cari_jalur(root, "tyrano")
    if dir_js and os.path.isdir(dir_js):
        for akar, _ds, fs in os.walk(dir_js):
            for f in sorted(fs):
                if not f.lower().endswith(".js"):
                    continue
                p = os.path.join(akar, f)
                try:
                    if os.path.getsize(p) > 4 * 1048576:
                        continue
                    with open(p, "rb") as fh:
                        t = fh.read().decode("utf-8", "replace")
                except OSError:
                    continue
                m = _RE_TYRANO_CG_JS.search(t)
                if m:
                    v = m.group(2)
                    nilai = v[1:-1] if v[0] in "\"'" else (True if v == "true" else 1)
                    wadah = (m.group(1), nilai)
                    break
            if wadah:
                break
    if not wadah:
        return None
    cg = []
    sc = _cari_jalur(root, "data", "scenario")
    if sc and os.path.isdir(sc):
        for akar, _ds, fs in os.walk(sc):
            for f in sorted(fs):
                if not f.lower().endswith(".ks"):
                    continue
                try:
                    with open(os.path.join(akar, f), "rb") as fh:
                        raw = fh.read()
                except OSError:
                    continue
                enc, bom = deteksi_enc(raw)
                t = raw[len(bom):].decode(enc, "replace")
                for m in _RE_TAG_CG.finditer(t):
                    s = (m.group(1) or m.group(2) or m.group(3) or "").strip()
                    if s and "&" not in s and "%" not in s and s not in cg:     # &f.x / %mp = nilai dinamis, lewati
                        cg.append(s)
    if not cg:
        return None
    return {"var": wadah[0], "nilai": wadah[1], "cg": cg[:5000]}


def flag_galeri_tyrano(root):
    """Flag sf galeri yang ditulis skenario/plugin game Tyrano sendiri ([eval exp="sf.cg01=1"], sf.kaisou_3 = true).
    -> {nama: nilai}."""
    teks = []
    d = _cari_jalur(root, "data")
    if d and os.path.isdir(d):
        for akar, _ds, fs in os.walk(d):
            for f in sorted(fs):
                low = f.lower()
                if not low.endswith((".ks", ".js")):
                    continue
                p = os.path.join(akar, f)
                try:
                    if os.path.getsize(p) > 4 * 1048576:
                        continue
                    with open(p, "rb") as fh:
                        raw = fh.read()
                except OSError:
                    continue
                enc, bom = deteksi_enc(raw)
                teks.append(raw[len(bom):].decode(enc, "replace"))
    return flag_sf_dari_teks(teks)


# TyranoBuilder: makro tb_cg / tb_replay (system/builder.ks) menulis sf.cg_id[id] = "on" dan sf.replay_id[id] = "on";
# tombol galeri/replay (tb_cg_image_button / tb_replay_image_button) terbuka bila id-nya ada di sana.
_RE_TB_ID = re.compile(r"""\[\s*tb_(cg|replay)(?:_image_button)?\b[^\]]*?\bid\s*=\s*(?:"([^"\n]+)"|'([^'\n]+)'|([^\s\]"']+))""", re.I)


def galeri_builder_tyrano(root):
    """-> {"cg_id": {id: "on"}, "replay_id": {id: "on"}} dari skenario TyranoBuilder, atau {} bila bukan."""
    sc = _cari_jalur(root, "data", "scenario")
    if not sc or not os.path.isdir(sc):
        return {}
    teks, makro = [], ""
    for akar, _ds, fs in os.walk(sc):
        for f in sorted(fs):
            if not f.lower().endswith(".ks"):
                continue
            try:
                with open(os.path.join(akar, f), "rb") as fh:
                    raw = fh.read()
            except OSError:
                continue
            enc, bom = deteksi_enc(raw)
            t = raw[len(bom):].decode(enc, "replace")
            if f.lower() == "builder.ks":
                makro = t
            teks.append(t)
    hasil = {}
    for jenis, wadah in (("cg", "cg_id"), ("replay", "replay_id")):
        if f"sf.{wadah}[mp.id]" not in makro:
            continue                                  # makro game ini lain: jangan menebak
        ids = {}
        for t in teks:
            for m in _RE_TB_ID.finditer(t):
                if m.group(1).lower() != jenis:
                    continue
                i = (m.group(2) or m.group(3) or m.group(4) or "").strip()
                if i and "&" not in i and "%" not in i:
                    ids[i] = "on"
        if ids:
            hasil[wadah] = dict(list(ids.items())[:2000])
    return hasil


def galeri_web(root, engine, manual=""):
    """Data galeri untuk menu ringan. MV/MZ: {"switch": [..], "sumber": "nama"|"manual"}; Tyrano: cg_tyrano(); None bila tidak ada."""
    if engine in ("MV", "MZ"):
        nomor = urai_nomor_switch(manual)
        if nomor:
            return {"switch": nomor, "sumber": "manual"}
        ditemukan = switch_galeri_mv(root)
        dari_plugin, plugin = switch_galeri_plugin_mv(root)
        nomor = [i for i, _ in ditemukan]
        nomor += [i for i in dari_plugin if i not in nomor]
        if nomor:
            sumber = "+".join(x for x, ada in (("nama", ditemukan), ("plugin", dari_plugin)) if ada)
            return {"switch": nomor[:BATAS_SWITCH_GALERI], "sumber": sumber,
                    "contoh": [n for _, n in ditemukan[:5]], "plugin": plugin[:5]}
        return None
    if engine == "TYRANO":
        g = cg_tyrano(root) or {}
        sf = flag_galeri_tyrano(root)
        if sf:
            g["sf"] = sf
        peta = galeri_builder_tyrano(root)
        if peta:
            g["peta"] = peta
        return g or None
    return None


def konfigurasi_menu_ringan(opsi, engine, root):
    """Konfigurasi window.__OCG_MENU_CFG__ atau None bila menu ringan tidak dipakai."""
    opsi = opsi or {}
    rpgm = engine in ("MV", "MZ")
    cheat = rpgm and bool(opsi.get("cheat", SET.get("apk_cheat", False)))
    if not (opsi.get("menu_ringan", SET.get("apk_menu_ringan", False)) or cheat) or engine not in MESIN_WEB:
        return None
    try:
        batas = int(opsi.get("fps_batas", SET.get("apk_menu_fps_batas", 0)) or 0)
    except (TypeError, ValueError):
        batas = 0
    galeri = galeri_web(root, engine, opsi.get("galeri_switch", SET.get("apk_menu_galeri_switch", "")))
    cfg = {"engine": engine, "gold": rpgm, "fpsCap": rpgm, "cheat": cheat,
           "fpsAwal": bool(opsi.get("fps_tampil", SET.get("apk_menu_fps_tampil", False))),
           "capAwal": batas if rpgm and batas in FPS_PILIHAN else 0}
    if galeri:
        cfg["galeri"] = {k: v for k, v in galeri.items() if k not in ("contoh", "plugin")}
    return cfg


def blok_menu_ringan(cfg):
    """Sisipan index.html (sebelum </body>) untuk menu ringan."""
    return ("<!-- OCG_MENU -->\n<script id=\"ocg-menu-cfg\">window.__OCG_MENU_CFG__ = " +
            json.dumps(cfg, ensure_ascii=True).replace("</", "<\\/") +
            ";</script>\n<script type=\"text/javascript\" src=\"js/ocg_menu.js\"></script>\n<!-- /OCG_MENU -->\n").encode()


def ringkas_menu_ringan(cfg):
    """Satu baris ringkasan untuk log build."""
    if not cfg:
        return ""
    g = cfg.get("galeri") or {}
    if "switch" in g:
        galeri = f"galeri {len(g['switch'])} switch" + (" (manual)" if g.get("sumber") == "manual" else
                                                          " (termasuk plugin galeri)" if "plugin" in str(g.get("sumber")) else "")
    elif "cg" in g or "sf" in g or "peta" in g:
        pt = g.get("peta") or {}
        galeri = "galeri " + " + ".join(x for x in ((f"{len(g['cg'])} CG" if g.get("cg") else ""),
                                                    (f"{len(g['sf'])} flag" if g.get("sf") else ""),
                                                    (f"{len(pt['cg_id'])} CG TyranoBuilder" if pt.get("cg_id") else ""),
                                                    (f"{len(pt['replay_id'])} replay" if pt.get("replay_id") else "")) if x)
    else:
        galeri = "galeri tidak terdeteksi"
    bagian = [galeri] + (["+gold"] if cfg.get("gold") else []) + ["FPS"] + (["batas FPS"] if cfg.get("fpsCap") else []) \
        + (["cheat"] if cfg.get("cheat") else [])
    return "menu game: " + ", ".join(bagian)


# Ikon tombol menu game (logo NgertiGame putih, latar transparan, 96x96 PNG = tajam sampai layar 3x).
IKON_MENU_GAME_B64 = (
    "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"
    "AAAAAElFTkSuQmCC"
)

JS_OCG_MENU = r"""/* js/ocg_menu.js (NgertiGame) - menu game: buka galeri, tambah gold, tampilan & batas FPS, cheat (MV/MZ), atur kontroler */
(function (G) {
  if (!G || G.__OCG_MENU_LOADED__) return;
  G.__OCG_MENU_LOADED__ = true;
  var cfg = G.__OCG_MENU_CFG__ || {};
  var RPGM = cfg.engine === 'MV' || cfg.engine === 'MZ';
  var KUNCI = 'ocg_menu_v1';
  var simpan = {};
  try { simpan = JSON.parse(G.localStorage.getItem(KUNCI)) || {}; } catch (e) { simpan = {}; }
  var st = {
    fps: simpan.fps != null ? !!simpan.fps : !!cfg.fpsAwal,
    cap: simpan.cap != null ? (Number(simpan.cap) || 0) : (Number(cfg.capAwal) || 0),
    tombol: simpan.tombol != null ? !!simpan.tombol : true
  };
  if (!cfg.fpsCap) st.cap = 0;
  function tulis() { try { G.localStorage.setItem(KUNCI, JSON.stringify(st)); } catch (e) {} }
  function fmt(n) { return String(Math.floor(n)).replace(/\B(?=(\d{3})+(?!\d))/g, '.'); }

  function mz() { return cfg.engine === 'MZ' || (G.Utils && G.Utils.RPGMAKER_NAME === 'MZ'); }
  function diDalamGame() {
    var SM = G.SceneManager, s = SM && SM._scene;
    if (!s || !G.$gameParty || !G.$gameSwitches) return false;
    if (G.Scene_Boot && s instanceof G.Scene_Boot) return false;
    if (G.Scene_Title && s instanceof G.Scene_Title) return false;
    if (G.Scene_Gameover && s instanceof G.Scene_Gameover) return false;
    return true;
  }
  var BELUM = 'Mulai atau muat game dulu (bukan di layar judul).';

  // ---------- aksi ----------
  function tambahGold(n) {
    if (!cfg.gold) return { ok: false, pesan: 'Tidak tersedia di game ini.' };
    if (!diDalamGame()) return { ok: false, pesan: BELUM };
    var p = G.$gameParty, a = p.gold();
    p.gainGold(n);
    var b = p.gold();
    if (b === a) return { ok: false, pesan: 'Gold sudah maksimal (' + fmt(b) + ').' };
    return { ok: true, pesan: 'Gold +' + fmt(b - a) + ' (sekarang ' + fmt(b) + ').' };
  }

  function bukaGaleri() {
    var g = cfg.galeri;
    if (!g) return { ok: false, pesan: 'Galeri game ini tidak terdeteksi.' };
    var n = 0, i;
    if (g.switch) {
      if (!diDalamGame()) return { ok: false, pesan: BELUM };
      for (i = 0; i < g.switch.length; i++) {
        if (!G.$gameSwitches.value(g.switch[i])) { G.$gameSwitches.setValue(g.switch[i], true); n++; }
      }
      return { ok: true, pesan: n ? n + ' switch galeri dinyalakan. Simpan game supaya tetap terbuka.' : 'Semua switch galeri sudah menyala.' };
    }
    if (g.cg || g.sf || g.peta) {
      var kag = G.TYRANO && G.TYRANO.kag;
      if (!kag || !kag.variable || !kag.variable.sf) return { ok: false, pesan: 'Game belum siap, coba lagi sebentar.' };
      var sf = kag.variable.sf, nf = 0, np = 0, k;
      if (g.cg) {
        if (!sf[g.var] || typeof sf[g.var] !== 'object') sf[g.var] = {};
        for (i = 0; i < g.cg.length; i++) {
          if (sf[g.var][g.cg[i]] !== g.nilai) { sf[g.var][g.cg[i]] = g.nilai; n++; }
        }
      }
      if (g.peta) {                                  // TyranoBuilder: sf.cg_id / sf.replay_id = {id: "on"}
        for (k in g.peta) {
          if (!Object.prototype.hasOwnProperty.call(g.peta, k)) continue;
          if (!sf[k] || typeof sf[k] !== 'object') sf[k] = {};
          for (var id in g.peta[k]) {
            if (Object.prototype.hasOwnProperty.call(g.peta[k], id) && sf[k][id] !== g.peta[k][id]) { sf[k][id] = g.peta[k][id]; np++; }
          }
        }
      }
      if (g.sf) {
        for (k in g.sf) {
          if (Object.prototype.hasOwnProperty.call(g.sf, k) && !sf[k]) { sf[k] = g.sf[k]; nf++; }
        }
      }
      try { if (kag.saveSystemVariable) kag.saveSystemVariable(); } catch (e) {}
      if (!n && !nf && !np) return { ok: true, pesan: 'Semua CG & adegan galeri sudah terbuka.' };
      return { ok: true, pesan: [n ? n + ' CG' : '', np ? np + ' replay/CG' : '', nf ? nf + ' flag galeri' : '']
        .filter(Boolean).join(' + ') + ' dibuka. Kembali ke judul lalu buka lagi menunya.' };
    }
    return { ok: false, pesan: 'Galeri game ini tidak terdeteksi.' };
  }

  // ---------- cheat (RPG Maker MV/MZ, bila dinyalakan saat build) ----------
  var dewa = false;
  function pakaiCheat() {
    if (!cfg.cheat || !RPGM) return { ok: false, pesan: 'Cheat tidak tersedia di game ini.' };
    if (!diDalamGame()) return { ok: false, pesan: BELUM };
    return null;
  }
  function anggota() { var p = G.$gameParty; return (p && p.members) ? p.members() : []; }
  function jagaDewa() {
    if (!dewa || !diDalamGame()) return;
    anggota().forEach(function (a) {
      if (a.hp < a.mhp) a.setHp(a.mhp);
      if (a.mp < a.mmp) a.setMp(a.mmp);
    });
  }
  function aturDewa(nyala) {
    var t = pakaiCheat(); if (t) return t;
    dewa = nyala == null ? !dewa : !!nyala;
    jagaDewa();
    return { ok: true, pesan: dewa ? 'God mode menyala: HP & MP party selalu penuh.' : 'God mode mati.' };
  }
  function tembus() {
    var t = pakaiCheat(); if (t) return t;
    var p = G.$gamePlayer;
    if (!p || !p.setThrough) return { ok: false, pesan: 'Pemain belum ada di peta.' };
    var baru = !(p.isThrough && p.isThrough());
    p.setThrough(baru);
    return { ok: true, pesan: baru ? 'Tembus tembok menyala.' : 'Tembus tembok mati.' };
  }
  function pulihkan() {
    var t = pakaiCheat(); if (t) return t;
    var m = anggota();
    m.forEach(function (a) { if (a.recoverAll) a.recoverAll(); });
    return { ok: true, pesan: m.length + ' anggota party dipulihkan.' };
  }
  function naikLevel(n) {
    var t = pakaiCheat(); if (t) return t;
    var naik = 0;
    anggota().forEach(function (a) {
      var maks = a.maxLevel ? a.maxLevel() : 99, baru = Math.min(maks, a.level + n);
      if (baru > a.level) { a.changeLevel(baru, false); naik++; }
    });
    return naik ? { ok: true, pesan: naik + ' anggota party naik ' + n + ' level (maks. level game).' } : { ok: false, pesan: 'Party sudah di level maksimal.' };
  }

  // ---------- batas FPS ----------
  var akhirMV = 0;
  function pasangCap() {
    if (!cfg.fpsCap) return true;
    if (mz()) {
      var app = G.Graphics && G.Graphics._app;
      if (!app || !app.ticker) return false;
      app.ticker.maxFPS = st.cap > 0 ? st.cap : 0;
      return true;
    }
    var SM = G.SceneManager;
    if (!SM || !SM.requestUpdate || !SM.update) return false;
    if (!SM.__ocgCap) {
      var asli = SM.requestUpdate;
      SM.requestUpdate = function () {
        if (!(st.cap > 0)) return asli.apply(this, arguments);
        if (this._stopped) return;
        var self = this;
        G.requestAnimationFrame(function tunggu(t) {
          if (st.cap > 0 && akhirMV && t - akhirMV < 1000 / st.cap - 2) { G.requestAnimationFrame(tunggu); return; }
          akhirMV = t;
          self.update();
        });
      };
      SM.__ocgCap = true;
    }
    return true;
  }
  function aturCap(n) {
    if (!cfg.fpsCap) return { ok: false, pesan: 'Batas FPS tidak tersedia di game ini.' };
    st.cap = Number(n) > 0 ? Number(n) : 0;
    tulis();
    pasangCap();
    return { ok: true, pesan: st.cap ? 'Batas FPS ' + st.cap + '.' : 'FPS mengikuti layar.' };
  }

  // ---------- hitung FPS ----------
  var hitung = 0, hitungDipasang = false;
  function pasangHitung() {
    if (hitungDipasang) return true;
    if (RPGM && mz()) {
      var app = G.Graphics && G.Graphics._app;
      if (!app || !app.ticker) return false;
      app.ticker.add(function () { hitung++; });
      return (hitungDipasang = true);
    }
    if (RPGM) {
      var SM = G.SceneManager;
      if (!SM || !SM.renderScene) return false;
      var r = SM.renderScene;
      SM.renderScene = function () { hitung++; return r.apply(this, arguments); };
      return (hitungDipasang = true);
    }
    return false;
  }
  var lupJalan = false;
  function lupCadangan() {                 // Tyrano / hook belum siap: hitung frame layar
    if (hitungDipasang || !st.fps) { lupJalan = false; return; }
    hitung++;
    G.requestAnimationFrame(lupCadangan);
  }

  function pantau() {                      // tunggu mesin game siap, lalu pasang hook (maks ±60 detik)
    var n = 0;
    (function coba() {
      var a = pasangCap(), b = RPGM ? pasangHitung() : true;
      if (!(a && b) && ++n < 600) G.setTimeout(coba, 100);
    })();
  }

  G.__OCG_MENU__ = { tambahGold: tambahGold, bukaGaleri: bukaGaleri, aturCap: aturCap, pasangCap: pasangCap,
                     pasangHitung: pasangHitung, keadaan: st, hitung: function () { return hitung; },
                     aturDewa: aturDewa, tembus: tembus, pulihkan: pulihkan, naikLevel: naikLevel, jagaDewa: jagaDewa,
                     dewa: function () { return dewa; } };
  pantau();
  if (cfg.cheat && G.setInterval) G.setInterval(jagaDewa, 500);
  if (typeof G.document === 'undefined') return;

  // ---------- tampilan ----------
  var D = G.document;
  function init() {
    var gaya = D.createElement('style');
    gaya.textContent = [
      '#ocg-menu-btn { position: fixed; left: 6px; top: 6px; left: calc(6px + env(safe-area-inset-left)); top: calc(6px + env(safe-area-inset-top)); width: 36px; height: 36px; border-radius: 50%; background: rgba(0,0,0,0.6) url("data:image/png;base64,__OCG_IKON__") center / 30px 30px no-repeat; border: 1px solid rgba(255,255,255,0.3); opacity: 0.5; z-index: 100010; padding: 0; }',
      '#ocg-menu-btn:active { opacity: 0.9; }',
      '#ocg-menu-btn.sembunyi { opacity: 0 !important; background: none; border-color: transparent; }',
      '#ocg-fps { position: fixed; left: 48px; top: 13px; left: calc(48px + env(safe-area-inset-left)); top: calc(13px + env(safe-area-inset-top)); padding: 2px 6px; border-radius: 6px; background: rgba(0,0,0,0.55); color: #7dff9a; font: 700 12px monospace; z-index: 100010; pointer-events: none; display: none; }',
      '#ocg-fps.on { display: block; }',
      '#ocg-menu-panel { position: fixed; inset: 0; background: rgba(6,10,24,0.72); z-index: 100011; display: none; align-items: center; justify-content: center; padding: 16px; padding: max(10px, env(safe-area-inset-top)) max(10px, env(safe-area-inset-right)) max(10px, env(safe-area-inset-bottom)) max(10px, env(safe-area-inset-left)); box-sizing: border-box; font-family: sans-serif; }',
      '#ocg-menu-panel.on { display: flex; }',
      '.ocg-m-kartu { background: #141d45; color: #fff; border: 1px solid #2e408a; border-radius: 14px; padding: 10px 12px; width: 100%; max-width: 300px; max-height: 100%; box-sizing: border-box; display: flex; flex-direction: column; }',
      /* kepala (judul + Tutup) tetap terlihat; isi menu bisa digulir bila lebih tinggi dari layar */
      '.ocg-m-kepala { flex: 0 0 auto; display: flex; justify-content: space-between; align-items: center; gap: 8px; }',
      '.ocg-m-isi { flex: 1 1 auto; min-height: 0; overflow-y: auto; -webkit-overflow-scrolling: touch; overscroll-behavior: contain; touch-action: pan-y; margin: 0 -4px; padding: 0 4px 2px; }',
      '.ocg-m-baris { display: flex; gap: 5px; margin-top: 5px; flex-wrap: wrap; }',
      '.ocg-m-b { flex: 1 1 auto; background: #1e2b63; border: 1px solid #394ea3; color: #fff; border-radius: 8px; padding: 6px 7px; font-size: 11.5px; font-weight: 700; line-height: 1.2; }',
      '.ocg-m-b.on { background: #1f9d63; border-color: #5fd39a; }',
      '.ocg-m-b.awas { background: #a3541f; border-color: #f0a060; }',
      '.ocg-m-pesan { margin-top: 5px; font-size: 11.5px; color: #c9d4ff; }',
      '.ocg-m-pesan:empty { display: none; }',
      '.ocg-m-kecil { font-size: 10.5px; color: #9aa6d6; margin-top: 6px; line-height: 1.3; }',
      /* layar mendatar/pendek: kartu lebih lebar, isi dua kolom agar menu muat tanpa banyak menggulir */
      '@media (orientation: landscape), (max-height: 520px) { .ocg-m-kartu { max-width: 560px; }'
        + ' .ocg-m-isi { display: flex; flex-wrap: wrap; align-content: flex-start; column-gap: 8px; }'
        + ' .ocg-m-isi > .ocg-m-baris { flex: 1 1 calc(50% - 8px); min-width: 0; }'
        + ' .ocg-m-isi > .ocg-m-kecil, .ocg-m-isi > .ocg-m-pesan, .ocg-m-isi > .ocg-m-lebar { flex: 1 1 100%; } }'
    ].join('\n');
    D.head.appendChild(gaya);

    var btn = D.createElement('button');
    btn.type = 'button'; btn.id = 'ocg-menu-btn'; btn.setAttribute('aria-label', 'Menu game');
    var fpsEl = D.createElement('div');
    fpsEl.id = 'ocg-fps';
    var panel = D.createElement('div');
    panel.id = 'ocg-menu-panel';
    var h = '<div class="ocg-m-kartu"><div class="ocg-m-kepala"><b>Menu</b>' +
      '<button type="button" class="ocg-m-b" style="flex:0 0 auto" id="ocg-m-tutup">Tutup</button></div><div class="ocg-m-isi" id="ocg-m-isi">';
    if (cfg.galeri) h += '<div class="ocg-m-baris"><button type="button" class="ocg-m-b" id="ocg-m-galeri">Buka galeri</button></div>';
    if (cfg.gold) h += '<div class="ocg-m-baris"><button type="button" class="ocg-m-b" id="ocg-m-g1">+10.000 Gold</button>' +
      '<button type="button" class="ocg-m-b" id="ocg-m-g2">+100.000 Gold</button></div>';
    if (cfg.cheat && RPGM) h += '<div class="ocg-m-kecil">Cheat</div><div class="ocg-m-baris">' +
      '<button type="button" class="ocg-m-b" id="ocg-m-dewa">God mode</button><button type="button" class="ocg-m-b" id="ocg-m-tembus">Tembus tembok</button></div>' +
      '<div class="ocg-m-baris"><button type="button" class="ocg-m-b" id="ocg-m-pulih">Pulihkan party</button><button type="button" class="ocg-m-b" id="ocg-m-level">+10 level party</button></div>';
    h += '<div class="ocg-m-baris"><button type="button" class="ocg-m-b" id="ocg-m-fps">Tampilkan FPS</button></div>';
    if (cfg.fpsCap) h += '<div class="ocg-m-kecil">Batas FPS (hemat baterai & HP tidak panas)</div><div class="ocg-m-baris ocg-m-lebar">' +
      '<button type="button" class="ocg-m-b" data-cap="0">Ikut layar</button><button type="button" class="ocg-m-b" data-cap="60">60</button>' +
      '<button type="button" class="ocg-m-b" data-cap="30">30</button></div>';
    h += '<div class="ocg-m-baris" id="ocg-m-pad-baris" style="display:none"><button type="button" class="ocg-m-b" id="ocg-m-pad">Atur kontroler</button></div>';
    if (G.OCTAPK && G.OCTAPK.bagikanLog) h += '<div class="ocg-m-baris"><button type="button" class="ocg-m-b" id="ocg-m-log">Kirim catatan masalah</button></div>';
    h += '<div class="ocg-m-baris"><button type="button" class="ocg-m-b" id="ocg-m-sembunyi">Sembunyikan tombol menu</button></div>' +
      '<div class="ocg-m-pesan" id="ocg-m-pesan"></div>' +
      '<div class="ocg-m-kecil">Tombol tersembunyi? Buka menu lewat pojok kiri atas, ketuk 3 jari, atau \u2630 Menu di bar gamepad.</div></div></div>';
    panel.innerHTML = h;
    [btn, panel].forEach(function (el) {
      ['touchstart', 'touchmove', 'touchend', 'touchcancel', 'mousedown', 'mousemove', 'mouseup', 'pointerdown', 'pointerup', 'wheel']
        .forEach(function (j) { el.addEventListener(j, function (e) { e.stopPropagation(); }, { passive: false }); });
    });
    D.body.appendChild(fpsEl);
    D.body.appendChild(panel);
    D.body.appendChild(btn);

    var pesanEl = D.getElementById('ocg-m-pesan');
    function pesan(r) { pesanEl.textContent = r.pesan; pesanEl.style.color = r.ok ? '#9ff0b8' : '#ffc38a'; }
    function buka() { panel.classList.add('on'); segarkan(); var isi = D.getElementById('ocg-m-isi'); if (isi) isi.scrollTop = 0; }
    function tutup() { panel.classList.remove('on'); pesanEl.textContent = ''; }
    function segarkan() {
      var f = D.getElementById('ocg-m-fps');
      f.classList.toggle('on', st.fps);
      f.textContent = st.fps ? 'FPS tampil' : 'Tampilkan FPS';
      panel.querySelectorAll('[data-cap]').forEach(function (b) { b.classList.toggle('on', Number(b.getAttribute('data-cap')) === st.cap); });
      btn.classList.toggle('sembunyi', !st.tombol);
      D.getElementById('ocg-m-sembunyi').textContent = st.tombol ? 'Sembunyikan tombol menu' : 'Tampilkan tombol menu';
      if (G.__OCG_PAD__ && G.__OCG_PAD__.tampilMenu) G.__OCG_PAD__.tampilMenu(!st.tombol);
      fpsEl.classList.toggle('on', st.fps);
      var dw = D.getElementById('ocg-m-dewa');
      if (dw) { dw.classList.toggle('on', dewa); dw.textContent = dewa ? 'God mode: nyala' : 'God mode'; }
      var tb = D.getElementById('ocg-m-tembus'), pl = G.$gamePlayer, tbOn = !!(pl && pl.isThrough && pl.isThrough());
      if (tb) { tb.classList.toggle('on', tbOn); tb.textContent = tbOn ? 'Tembus: nyala' : 'Tembus tembok'; }
      D.getElementById('ocg-m-pad-baris').style.display = G.__OCG_PAD__ ? 'flex' : 'none';
    }
    btn.addEventListener('click', function () { panel.classList.contains('on') ? tutup() : buka(); });
    D.getElementById('ocg-m-tutup').addEventListener('click', tutup);
    panel.addEventListener('click', function (e) { if (e.target === panel) tutup(); });
    var gEl = D.getElementById('ocg-m-galeri'), yakinSampai = 0;
    if (gEl) gEl.addEventListener('click', function () {
      var kini = Date.now();
      if (kini > yakinSampai) {            // ketuk dua kali: perubahan ini ikut tersimpan di save
        yakinSampai = kini + 3000;
        gEl.classList.add('awas'); gEl.textContent = 'Yakin? Ketuk lagi';
        G.setTimeout(function () { gEl.classList.remove('awas'); gEl.textContent = 'Buka galeri'; }, 3000);
        return;
      }
      yakinSampai = 0;
      gEl.classList.remove('awas'); gEl.textContent = 'Buka galeri';
      pesan(bukaGaleri());
    });
    var g1 = D.getElementById('ocg-m-g1'), g2 = D.getElementById('ocg-m-g2');
    if (g1) g1.addEventListener('click', function () { pesan(tambahGold(10000)); });
    if (g2) g2.addEventListener('click', function () { pesan(tambahGold(100000)); });
    [['ocg-m-dewa', function () { return aturDewa(); }], ['ocg-m-tembus', tembus], ['ocg-m-pulih', pulihkan],
     ['ocg-m-level', function () { return naikLevel(10); }]].forEach(function (x) {
      var el = D.getElementById(x[0]);
      if (el) el.addEventListener('click', function () { pesan(x[1]()); segarkan(); });
    });
    var logEl = D.getElementById('ocg-m-log');
    if (logEl) logEl.addEventListener('click', function () { try { G.OCTAPK.bagikanLog(); } catch (e) {} });
    D.getElementById('ocg-m-pad').addEventListener('click', function () {
      tutup();
      if (G.__OCG_PAD__) G.__OCG_PAD__.bukaAtur();
    });
    D.getElementById('ocg-m-fps').addEventListener('click', function () {
      st.fps = !st.fps; tulis(); segarkan(); jalankanFps();
    });
    panel.querySelectorAll('[data-cap]').forEach(function (b) {
      b.addEventListener('click', function () { pesan(aturCap(Number(b.getAttribute('data-cap')))); segarkan(); });
    });
    D.getElementById('ocg-m-sembunyi').addEventListener('click', function () {
      st.tombol = !st.tombol; tulis(); segarkan();
      pesan(st.tombol ? { ok: true, pesan: 'Tombol menu tampil lagi.' }
                      : { ok: true, pesan: 'Tombol disembunyikan. Buka menu lagi dengan mengetuk pojok kiri atas atau ketuk 3 jari.' });
    });
    // ketuk 3 jari: didengar di fase capture pada window, jadi tetap terbaca walau jari menyentuh gamepad
    // (tombol gamepad menghentikan sentuhan agar tidak sampai ke game)
    (G.addEventListener ? G : D).addEventListener('touchstart', function (e) {
      if (e.touches && e.touches.length >= 3 && !panel.classList.contains('on')) buka();
    }, { passive: true, capture: true });
    G.__OCG_MENU__.buka = buka;
    if (G.__OCG_PAD__ && G.__OCG_PAD__.pasangMenu) G.__OCG_PAD__.pasangMenu(buka);

    var jam = null, awalHitung = 0, awalWaktu = 0;
    function jalankanFps() {
      if (!st.fps) { if (jam) { G.clearInterval(jam); jam = null; } fpsEl.classList.remove('on'); return; }
      fpsEl.classList.add('on');
      if (!hitungDipasang && !lupJalan && G.requestAnimationFrame) { lupJalan = true; G.requestAnimationFrame(lupCadangan); }
      if (jam) return;
      awalHitung = hitung; awalWaktu = Date.now();
      fpsEl.textContent = '-- FPS';
      jam = G.setInterval(function () {
        var t = Date.now(), dt = t - awalWaktu;
        if (dt <= 0) return;
        var f = Math.round((hitung - awalHitung) * 1000 / dt);
        awalHitung = hitung; awalWaktu = t;
        fpsEl.textContent = f + ' FPS';
        fpsEl.style.color = f >= 50 ? '#7dff9a' : (f >= 28 ? '#ffe27a' : '#ff8a8a');
      }, 500);
    }
    segarkan();
    jalankanFps();
  }
  D.readyState === 'loading' ? D.addEventListener('DOMContentLoaded', init) : init();
})(typeof window !== 'undefined' ? window : this);
"""
JS_OCG_MENU = JS_OCG_MENU.replace("__OCG_IKON__", IKON_MENU_GAME_B64)
