# Bagian dari penerjemah.py (rpgm_xp_vx_ace). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# RPG MAKER XP / VX / VX ACE  (bawaan lewat Python di rgss_python.py; skrip Ruby di sini bila dipilih)
# ==========================================================
RUBY_HELPER = r'''# -*- coding: utf-8 -*-
# Dibuat otomatis oleh penerjemah.py. Membaca/menulis file Marshal RPG Maker dengan aman.
require 'json'

UD = %w[Table Color Tone Rect]
class UDDasar
  def self._load(s); o = allocate; o.instance_variable_set(:@raw, s); o; end
  def _dump(_l); @raw; end
end

def pastikan_kelas(nama)
  induk = Object
  bagian = nama.split('::')
  bagian.each_with_index do |p, i|
    unless induk.const_defined?(p, false)
      if bagian.size == 1 && UD.include?(p)
        induk.const_set(p, Class.new(UDDasar))
      elsif i == 0 && p == 'RPG'
        induk.const_set(p, Module.new)
      else
        induk.const_set(p, Class.new)
      end
    end
    induk = induk.const_get(p, false)
  end
  induk
end

def muat(path)
  data = File.binread(path)
  begin
    Marshal.load(data)
  rescue ArgumentError => e
    if e.message =~ /undefined class\/module (\S+)/
      pastikan_kelas($1)
      retry
    end
    raise
  end
end

def ke_utf8(s)
  e = s.encoding
  return s if e == Encoding::UTF_8 && s.valid_encoding?
  if e == Encoding::ASCII_8BIT || e == Encoding::US_ASCII || e == Encoding::UTF_8
    b = s.dup.force_encoding('UTF-8')
    return b if b.valid_encoding?
    begin
      return s.dup.force_encoding('Shift_JIS').encode('UTF-8')
    rescue
      return b.scrub('?')
    end
  end
  s.encode('UTF-8', invalid: :replace, undef: :replace, replace: '?')
end

def dari_asli(asli, tl)
  e = asli.encoding
  if e == Encoding::UTF_8
    tl.dup.force_encoding('UTF-8')
  elsif e == Encoding::ASCII_8BIT || e == Encoding::US_ASCII
    if asli.dup.force_encoding('UTF-8').valid_encoding?
      tl.b
    else
      tl.encode('Shift_JIS', invalid: :replace, undef: :replace, replace: '?').b
    end
  else
    tl.encode(e, invalid: :replace, undef: :replace, replace: '?')
  end
end

ATTR = %w[@name @nickname @description @profile @message1 @message2 @message3 @message4 @game_title @currency_unit @display_name]
KONTEN = %w[@terms @words @elements @skill_types @weapon_types @armor_types @equip_types @basic @params @etypes @commands]
SKIP_NAMA = %w[RPG::Event RPG::Troop RPG::CommonEvent RPG::Tileset RPG::Animation RPG::MapInfo]
NAMA_OK = %w[RPG::Actor RPG::Class RPG::Skill RPG::Item RPG::Weapon RPG::Armor RPG::Enemy RPG::State]

class Pekerja
  attr_reader :keluar, :dipakai
  attr_accessor :hanya_nama, :ekstra, :wajah
  JP_RE = /[\u3040-\u30ff\u3400-\u9fff]/
  def initialize(mode, tl, xp, maks)
    @mode = mode; @tl = tl || {}; @xp = xp; @maks = maks; @ekstra = false
    @keluar = []; @dipakai = 0; @seen = {}
  end

  def layak?(s)
    t = s.strip
    return false if t.empty? || t =~ /\A\d+\z/
    return false if t =~ /[\x00-\x08\x0b\x0c\x0e-\x1f]/   # data biner (Table dsb), bukan teks
    return false unless t.valid_encoding?
    true
  end

  def cmd?(c)
    !c.nil? && !c.is_a?(String) && !c.is_a?(Numeric) && !c.is_a?(Symbol) && c != true && c != false &&
      c.instance_variable_defined?(:@code)
  end

  def kode(c); c.instance_variable_get(:@code); end
  def par(c); c.instance_variable_get(:@parameters); end

  def baru_cmd(contoh, kd, parameters)
    o = contoh.class.allocate
    o.instance_variable_set(:@code, kd)
    o.instance_variable_set(:@indent, contoh.instance_variable_get(:@indent))
    o.instance_variable_set(:@parameters, parameters)
    o
  end

  # ekstrak: kembalikan nil. inject: kembalikan string pengganti (atau nil bila tak ada)
  def teks(path, str)
    s = ke_utf8(str)
    return nil unless layak?(s)
    if @mode == :ekstrak
      h = { 'path' => path, 'original' => s }
      h['grup'] = @label if @label
      @keluar << h
      return nil
    end
    v = @tl[path]
    return nil if v.nil? || v[0] != s || v[1].to_s.strip.empty?
    @dipakai += 1
    dari_asli(str, v[1])
  end

  def teks_grup(path, mentah)
    s = mentah.map { |x| ke_utf8(x) }.join("\n")
    return nil unless layak?(s)
    if @mode == :ekstrak
      h = { 'path' => path, 'original' => s }
      h['wajah'] = 1 if @wajah
      h['grup'] = @label if @label
      @keluar << h
      return nil
    end
    v = @tl[path]
    return nil if v.nil? || v[0] != s || v[1].to_s.strip.empty?
    @dipakai += 1
    v[1]
  end

  def walk(obj, path, tm)
    return if obj.nil? || obj.is_a?(Numeric) || obj.is_a?(Symbol) || obj == true || obj == false || obj.is_a?(String)
    return if obj.is_a?(UDDasar)   # Table/Color/Tone/Rect = data biner, jangan disentuh
    return if @seen[obj.object_id]
    @seen[obj.object_id] = true
    case obj
    when Array
      awal = obj.compact.first
      if cmd?(awal)
        proses_list(obj, path)
      else
        obj.each_with_index do |x, i|
          if x.is_a?(String)
            if tm
              r = teks("#{path}/#{i}", x); obj[i] = r if r
            end
          else
            walk(x, "#{path}/#{i}", tm)
          end
        end
      end
    when Hash
      obj.keys.each do |k|
        x = obj[k]
        if x.is_a?(String)
          if tm
            r = teks("#{path}/#{k}", x); obj[k] = r if r
          end
        else
          walk(x, "#{path}/#{k}", tm)
        end
      end
    else
      lama_label = @label
      cn = obj.class.name.to_s
      if %w[RPG::Event RPG::CommonEvent RPG::Troop].include?(cn)
        jenis_ev = { 'RPG::Event' => 'Event', 'RPG::CommonEvent' => 'Event umum #', 'RPG::Troop' => 'Troop #' }[cn]
        @label = "#{jenis_ev}#{cn == 'RPG::Event' ? ' ' : ''}#{obj.instance_variable_get(:@id)} '#{ke_utf8(obj.instance_variable_get(:@name).to_s)}'"
      end
      obj.instance_variables.each do |iv|
        v = obj.instance_variable_get(iv); n = iv.to_s
        ok_nama = !(n == '@name' && (SKIP_NAMA.include?(obj.class.name) || !NAMA_OK.include?(obj.class.name)))
        tm2 = tm || (ATTR.include?(n) && ok_nama) || KONTEN.include?(n)
        tm2 = (n == '@name' && NAMA_OK.include?(obj.class.name)) if @hanya_nama   # database sensitif: hanya nama
        if v.is_a?(String)
          if tm2
            r = teks("#{path}/#{n}", v); obj.instance_variable_set(iv, r) if r
          end
        else
          walk(v, "#{path}/#{n}", tm2)
        end
      end
      @label = lama_label
    end
  end

  # Literal string ber-Jepang di dalam teks skrip (command 355/655). Pengganti dihitung per literal.
  def skrip_ganti(path, kode_teks)
    k = -1
    kode_teks.gsub(/"((?:[^"\\\n]|\\.)*)"|'((?:[^'\\\n]|\\.)*)'/) do
      m = Regexp.last_match
      dq = !m[1].nil?
      isi = dq ? m[1] : m[2]
      next m[0] unless isi =~ JP_RE
      k += 1
      aman = (m.pre_match =~ /\$game_message\.(?:texts|choices)\.push\s*\(\s*\z/) ? true : false
      r = teks("#{path}/#{aman ? 'script_aman' : 'script'}/#{k}", isi)
      if r.nil?
        m[0]
      else
        r = r.to_s.gsub("\n", " ").gsub("\r", "")
        if dq
          r = r.gsub(/(?<!\\)"/) { "\\\"" }
          "\"#{r}\""
        else
          r = r.gsub(/(?<!\\)'/) { "\\'" }
          "'#{r}'"
        end
      end
    end
  end

  def proses_list(list, path)
    baru = []; i = 0; n = list.size
    while i < n
      c = list[i]
      unless cmd?(c)
        baru << c; i += 1; next
      end
      kd = kode(c); p = par(c)
      if kd == 101
        j = i + 1; body = []
        while j < n && cmd?(list[j]) && kode(list[j]) == 401
          body << list[j]; j += 1
        end
        mentah = []
        mentah << p[0] if @xp && p[0].is_a?(String)
        body.each { |b| mentah << par(b)[0] if par(b)[0].is_a?(String) }
        if mentah.empty?
          baru << c; baru.concat(body)
        else
          @wajah = (!@xp && p[0].is_a?(String) && !p[0].empty?)
          tl = teks_grup("#{path}/#{i}/dialogue", mentah)
          @wajah = false
          if tl.nil?
            baru << c; baru.concat(body)
          else
            baris = tl.split("\n", -1)
            kotak = (@maks > 0 && baris.size > @maks) ? baris.each_slice(@maks).to_a : [baris]
            ref = mentah.first
            kotak.each_with_index do |ck, k|
              h = (k == 0) ? c : Marshal.load(Marshal.dump(c))
              if @xp
                h.instance_variable_get(:@parameters)[0] = dari_asli(ref, ck[0])
                isi = ck[1..-1] || []
              else
                isi = ck
              end
              baru << h
              isi.each { |b| baru << baru_cmd(c, 401, [dari_asli(ref, b)]) }
            end
          end
        end
        i = j; next
      elsif @ekstra && kd == 108 && p[0].is_a?(String)
        j = i + 1; body = []
        while j < n && cmd?(list[j]) && kode(list[j]) == 408
          body << list[j]; j += 1
        end
        mentah = [p[0]] + body.map { |b| par(b)[0] }.select { |x| x.is_a?(String) }
        gabung = mentah.map { |x| ke_utf8(x) }.join("\n")
        tl = (gabung =~ JP_RE && gabung !~ /\A\s*<[^>]*>\s*\z/) ? teks_grup("#{path}/#{i}/comment", mentah) : nil
        if tl.nil?
          baru << c; baru.concat(body)
        else
          baris = tl.split("\n", -1)
          c.instance_variable_get(:@parameters)[0] = dari_asli(mentah.first, baris[0].to_s)
          baru << c
          (baris[1..-1] || []).each { |b| baru << baru_cmd(c, 408, [dari_asli(mentah.first, b)]) }
        end
        i = j; next
      elsif @ekstra && kd == 355 && p[0].is_a?(String)
        j = i + 1; body = []
        while j < n && cmd?(list[j]) && kode(list[j]) == 655
          body << list[j]; j += 1
        end
        semua = ([p[0]] + body.map { |b| par(b)[0].to_s }).map { |x| ke_utf8(x) }
        gabung = semua.join("\n")
        if gabung =~ JP_RE
          baru_teks = skrip_ganti("#{path}/#{i}", gabung)
          if baru_teks != gabung
            bl = baru_teks.split("\n", -1)
            c.instance_variable_get(:@parameters)[0] = dari_asli(p[0], bl[0].to_s)
            baru << c
            bl[1..-1].to_a.each { |b| baru << baru_cmd(c, 655, [dari_asli(p[0], b)]) }
            i = j; next
          end
        end
        baru << c; baru.concat(body)
        i = j; next
      elsif kd == 105
        j = i + 1; body = []
        while j < n && cmd?(list[j]) && kode(list[j]) == 405
          body << list[j]; j += 1
        end
        mentah = body.map { |b| par(b)[0] }.select { |x| x.is_a?(String) }
        tl = mentah.empty? ? nil : teks_grup("#{path}/#{i}/scroll", mentah)
        baru << c
        if tl.nil?
          baru.concat(body)
        else
          tl.split("\n", -1).each { |b| baru << baru_cmd(c, 405, [dari_asli(mentah.first, b)]) }
        end
        i = j; next
      elsif kd == 102 && p[0].is_a?(Array)
        p[0].each_with_index do |x, k|
          next unless x.is_a?(String)
          r = teks("#{path}/#{i}/choices/#{k}", x); p[0][k] = r if r
        end
      elsif (kd == 320 || kd == 324) && p[1].is_a?(String)
        r = teks("#{path}/#{i}/name", p[1]); p[1] = r if r
      elsif kd == 325 && p[1].is_a?(String)
        r = teks("#{path}/#{i}/profile", p[1]); p[1] = r if r
      end
      baru << c; i += 1
    end
    list.replace(baru) if @mode == :inject
  end
end

spec = JSON.parse(File.read(ARGV[0], encoding: 'UTF-8'))
hasil = { 'entries' => [], 'errors' => [], 'dipakai' => 0 }
spec['jobs'].each do |job|
  begin
    data = muat(job['src'])
    w = Pekerja.new(spec['mode'].to_sym, job['tl'], spec['xp'], spec['maks'].to_i)
    w.hanya_nama = job['nama_saja'] ? true : false
    w.ekstra = spec['ekstra'] ? true : false
    w.walk(data, '', false)
    if spec['mode'] == 'ekstrak'
      w.keluar.each { |e| hasil['entries'] << e.merge('file' => File.basename(job['src'])) }
    else
      File.binwrite(job['dst'], Marshal.dump(data))
      hasil['dipakai'] += w.dipakai
    end
  rescue Exception => e
    hasil['errors'] << "#{File.basename(job['src'])}: #{e.class}: #{e.message[0, 120]}"
  end
end
File.write(ARGV[1], JSON.generate(hasil), encoding: 'UTF-8')
'''

ABAIKAN_RGSS = {"scripts", "animations", "mapinfos", "tilesets"}

RUBY_CAKUPAN = RUBY_HELPER.split("spec = JSON.parse")[0] + r'''
require 'zlib'
# Kumpulkan SEMUA string di setiap file data (+ literal di Scripts) untuk laporan cakupan ekstraksi.
def kumpul(obj, path, out, seen, d = 0)
  return if d > 80 || obj.nil? || obj.is_a?(Numeric) || obj.is_a?(Symbol) || obj == true || obj == false || obj.is_a?(UDDasar)
  if obj.is_a?(String)
    s = ke_utf8(obj)
    out << [path, s] if s.valid_encoding? && s =~ /[[:alpha:]]/
    return
  end
  return if seen[obj.object_id]
  seen[obj.object_id] = true
  return if obj.class.name.to_s =~ /\ARPG::(BGM|BGS|ME|SE|AudioFile|MoveRoute|MoveCommand)\z/   # nama file audio / rute gerak
  if obj.instance_variable_defined?(:@code) && LEWAT_CMD.include?(obj.instance_variable_get(:@code))
    return
  end
  case obj
  when Array then obj.each_with_index { |x, i| kumpul(x, "#{path}/#{seg(x, i)}", out, seen, d + 1) }
  when Hash then obj.each { |k, x| kumpul(x, "#{path}/#{k.is_a?(Integer) ? '#' : k}", out, seen, d + 1) }
  else
    obj.instance_variables.each do |iv|
      n = iv.to_s
      next if n =~ /_names?\z/ && n != '@display_name'          # nama file grafis (@face_name, @battler_name, ...)
      next if n == '@name' && obj.class.name.to_s =~ /\ARPG::(Event|CommonEvent|Troop|Tileset|Animation|MapInfo)\z/  # hanya tampil di editor
      kumpul(obj.instance_variable_get(iv), "#{path}/#{iv}", out, seen, d + 1)
    end
  end
end
# 402/403 = cabang pilihan (duplikat teks 102); 231 gambar; 241-250 audio; 261 video; 322/323 ganti grafis
LEWAT_CMD = [402, 403, 231, 241, 245, 249, 250, 261, 322, 323]

def seg(x, i)
  if !x.is_a?(String) && !x.is_a?(Numeric) && !x.nil? && x.instance_variable_defined?(:@code)
    "cmd#{x.instance_variable_get(:@code)}"
  else
    '#'
  end
end

data_dir, f_out = ARGV
hasil = { 'strings' => [], 'errors' => [] }
Dir.children(data_dir).sort.each do |f|
  next unless f =~ /\.(rvdata2|rvdata|rxdata)\z/i
  next if f =~ /\A(animations|tilesets|mapinfos)\./i
  begin
    obj = muat(File.join(data_dir, f))
    out = []
    if f =~ /\Ascripts\./i
      obj.each do |sc|
        next unless sc.is_a?(Array) && sc[2].is_a?(String)
        kode = ke_utf8(Zlib::Inflate.inflate(sc[2])) rescue next
        nama = ke_utf8(sc[1].to_s)
        kode.scan(/"((?:[^"\\\n]|\\.)*)"|'((?:[^'\\\n]|\\.)*)'/) { |a, b| out << ["/#{nama}", a || b] }
      end
    else
      kumpul(obj, '', out, {})
    end
    out.each { |p, t| hasil['strings'] << [f, p, t] }
  rescue Exception => e
    hasil['errors'] << "#{f}: #{e.class}: #{e.message[0, 120]}"
  end
end
File.write(f_out, JSON.generate(hasil), encoding: 'UTF-8')
'''


def _layak_cakupan(t, jepang):
    t = t.strip()
    if jepang:
        return bool(JP.search(t))
    if re.search(r"^[\w./\\-]+\.(png|ogg|wav|mp3|m4a|rb|txt|json)$", t, re.I) or re.fullmatch(r"[\w:.$@]+", t):
        return False                                   # nama file / pengenal kode
    return len(re.findall(r"[A-Za-z]{2,}", t)) >= 2 and len(re.findall(r"[A-Za-z]", t)) >= 8


def rgss_cakupan(pr):
    """Bandingkan semua string di folder Data (+ Scripts) dengan yang sudah diekstrak. Tulis cakupan.txt."""
    data_dir = ci(pr.root, "data")
    if not data_dir:
        print("Folder Data tidak ditemukan.")
        return
    print("Memindai semua string di folder Data (bisa agak lama)...")
    if rgss_pakai_ruby():
        helper = os.path.join(pr.kerja, "rgss_cakupan.rb")
        with open(helper, "w", encoding="utf-8") as f:
            f.write(RUBY_CAKUPAN)
        f_out = os.path.join(pr.kerja, "_cakupan.json")
        r = subprocess.run([cari_ruby(), helper, data_dir, f_out], capture_output=True, text=True, encoding="utf-8")
        if not os.path.exists(f_out):
            print("Ruby gagal: " + (r.stderr or r.stdout)[:400])
            return
        hasil = baca_json(f_out)
        os.remove(f_out)
    else:
        hasil = rgss_cakupan_python(data_dir)
    entries = muat_teks(pr)["entries"] if ada_teks(pr) else []
    tj = muat_tinjau(pr) or {}
    sudah, di_tinjau = set(), set()
    for e in entries:
        for b in str(e.get("original", "")).split("\n"):
            if b.strip():
                sudah.add(b.strip())
    for e in tj.get("entries") or []:
        for b in str(e.get("original", "")).split("\n"):
            if b.strip():
                di_tinjau.add(b.strip())
    for e in entries:
        for b in str(e.get("translation", "")).split("\n"):   # file yang sudah di-inject
            if b.strip():
                sudah.add(b.strip())
    jepang = deteksi_bahasa(entries).startswith(("Jepang", "campuran")) if entries else True
    grup, total, lewat_file = {}, 0, set(rgss_lewati())
    for f, p, t in hasil["strings"]:
        if not _layak_cakupan(t, jepang):
            continue
        total += 1
        if t.strip() in sudah:
            continue
        pola_p = re.sub(r"/\d+", "/#", p)
        stem = os.path.splitext(f)[0]
        if t.strip() in di_tinjau or ((stem.lower().startswith("scripts") or re.search(r"cmd(355|655|108|408)", p))
                                      and any(x in t for x in di_tinjau if len(x) >= 2)):
            pola_p += "  [ada di perlu_tinjau/skrip_dan_komentar.json, belum disetujui/disuntik]"
        kunci = (re.sub(r"\d+$", "###", stem) if re.fullmatch(r"(?i)map\d+", stem) else stem, pola_p)
        g = grup.setdefault(kunci, {"n": 0, "contoh": [], "file": set()})
        g["n"] += 1
        g["file"].add(f)
        if len(g["contoh"]) < 3:
            g["contoh"].append(t.strip().replace("\n", " ")[:90])
    hilang = sum(g["n"] for g in grup.values())
    out = [f"LAPORAN CAKUPAN EKSTRAKSI  {pr.nama}  ({pr.varian})",
           f"String berteks di Data: {total}  |  sudah terekstrak: {total - hilang}  |  BELUM: {hilang}", "",
           "Penjelasan lokasi yang sering muncul:",
           "  Scripts/...          = teks di dalam skrip Ruby (menu/HUD/pesan buatan script). Tidak bisa di-inject otomatis.",
           "  .../cmd355, cmd655   = perintah Script di event  -> aktifkan Pengaturan 19 + setujui di menu 12",
           "  .../cmd108, cmd408   = Comment di event (sering dibaca script pesan) -> sama seperti di atas",
           "  .../cmd356           = Plugin/Script command",
           "  .../@note            = notetag database (sering dipakai script untuk teks)",
           "  Items/Skills/...     = database; diatur Pengaturan 17 (db_mode)",
           ""]
    for (stem, pp), g in sorted(grup.items(), key=lambda x: -x[1]["n"]):
        catatan = "  [file dilewati pengaturan]" if stem.lower() in lewat_file else ""
        out.append(f"{g['n']:>6}  {stem}{pp}{catatan}")
        for c in g["contoh"]:
            out.append(f"          contoh: {c}")
    if hasil["errors"]:
        out += ["", "File yang tidak terbaca:"] + [f"  {e}" for e in hasil["errors"]]
    f_lap = os.path.join(pr.kerja, "cakupan.txt")
    with open(f_lap, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    UI.kotak("Cakupan ekstraksi", [f"Total string berteks : {total}", f"Sudah terekstrak    : {total - hilang}",
                                   f"Belum terekstrak    : {hilang}"] +
             [f"{g['n']:>5}  {k[0]}{k[1]}"[:70] for k, g in sorted(grup.items(), key=lambda x: -x[1]["n"])[:8]] +
             [f"Rincian: {f_lap}"])


def cari_ruby():
    return shutil.which("ruby")


def rgss_urutan_file(data_dir, ext):
    semua = [x for x in os.listdir(data_dir) if x.lower().endswith(ext) and os.path.splitext(x)[0].lower() not in ABAIKAN_RGSS]
    low = {os.path.splitext(x)[0].lower(): x for x in semua}
    urut = []
    for n in ["system"] + [x.lower() for x in FILE_DB]:
        if n in low:
            urut.append(low.pop(n))
    peta = sorted([x for k, x in low.items() if re.fullmatch(r"map\d+", k)])
    for x in peta:
        low.pop(os.path.splitext(x)[0].lower())
    urut += peta
    for n in ("commonevents", "troops"):
        if n in low:
            urut.append(low.pop(n))
    urut += sorted(low.values())      # file data tambahan buatan script custom (dulu terlewat)
    return urut


def jalankan_ruby(pr, spec):
    """Ekstrak/inject file data RGSS. Bawaan lewat Python (rgss_python.py, tanpa Ruby); Ruby hanya bila dipilih."""
    if not rgss_pakai_ruby():
        return rgss_jalankan_python(spec)
    ruby = cari_ruby()
    helper = os.path.join(pr.kerja, "rgss_helper.rb")
    with open(helper, "w", encoding="utf-8") as f:
        f.write(RUBY_HELPER)
    f_spec, f_out = os.path.join(pr.kerja, "_spec.json"), os.path.join(pr.kerja, "_hasil.json")
    simpan_json(f_spec, spec, rapat=True)
    if os.path.exists(f_out):
        os.remove(f_out)
    r = subprocess.run([ruby, helper, f_spec, f_out], capture_output=True, text=True, encoding="utf-8")
    if not os.path.exists(f_out):
        raise RuntimeError("Ruby gagal: " + (r.stderr or r.stdout)[:400])
    hasil = baca_json(f_out)
    for k in ("_spec.json", "_hasil.json"):
        try:
            os.remove(os.path.join(pr.kerja, k))
        except OSError:
            pass
    return hasil


SENSITIF_DB = ("items", "skills", "weapons", "armors", "states", "classes", "enemies")


def rgss_lewati():
    s = {str(x).strip().lower() for x in SET.get("rgss_lewati", [])}
    if SET.get("db_mode", "aman") == "dialog":
        s |= set(SENSITIF_DB) | {"system"}
    return s


def nama_saja(nama):
    """File database sensitif yang hanya diambil namanya (mode 'nama')."""
    return False                       # mode "nama" versi lama sudah diganti mode "aman" (poin 13)


def file_dilewati(nama):
    stem = os.path.splitext(os.path.basename(nama))[0].lower()
    return any(fnmatch.fnmatch(stem, p) for p in rgss_lewati())


def rgss_ekstrak(pr):
    data_dir = ci(pr.root, "data")
    ext = {"VXAce": ".rvdata2", "VX": ".rvdata", "XP": ".rxdata"}[pr.varian]
    lewati = rgss_lewati()
    jobs = [{"src": pr.cadangkan(os.path.join(data_dir, n)), "nama_saja": nama_saja(n)}
            for n in rgss_urutan_file(data_dir, ext) if not file_dilewati(n)]
    if SET.get("db_mode", "aman") == "aman":
        print("  Database & System: mode aman (nama/istilah yang dipakai script/plugin akan ditahan).")
    if lewati:
        print("  File sensitif dilewati: " + ", ".join(sorted(lewati)) + "  (ubah di Pengaturan no. 14)")
    # satu pekerjaan Ruby per grup file agar urutan file terjaga
    tinjau = [] if SET.get("ekstrak_tinjau", True) else None
    ekstra = bool(SET.get("rgss_skrip_teks")) or tinjau is not None
    hasil = jalankan_ruby(pr, {"mode": "ekstrak", "xp": pr.varian == "XP", "maks": 0, "jobs": jobs, "ekstra": ekstra})
    for er in hasil["errors"]:
        nm = er.split(":")[0]
        if os.path.exists(os.path.join(data_dir, nm)):
            mv_catat_gagal(pr, os.path.join(data_dir, nm), nm, ValueError(er))
        else:
            print(f"[SKIP] {er}")
    entries = []
    PENANDA_GAME["kenal"] = penanda_kenal(pr)
    for e in hasil["entries"]:
        p = e["path"]
        if tinjau is not None and (p.endswith("/comment") or "/script/" in p or "/script_aman/" in p):
            if p.endswith("/comment"):
                k = komentar_entri(e["file"], p, e["original"])      # penanda skrip dikunci, hanya teksnya yang diambil
                if k:
                    tinjau.append(k)
                    if e.get("grup"):
                        k["grup"] = e["grup"]
            elif "/script_aman/" in p:
                tinjau.append(_entri_tinjau(e["file"], p, e["original"], "script_aman"))
            else:
                tinjau.append(_entri_tinjau(e["file"], p, e["original"], "script_manual", alasan="script:355 (literal)"))
            continue
        kind = "dialog" if p.endswith(("/dialogue", "/scroll", "/comment", "/profile")) else "pilihan" if "/choices/" in p else \
            "sistem" if ("/script/" in p or "/script_aman/" in p) else "nama" if re.search(r"/\d+/name$", p) else "database"
        ent = entri(e["file"], p, e["original"], kind)
        if e.get("wajah"):
            ent["wajah"] = 1
        if e.get("grup"):
            ent["grup"] = e["grup"]
        entries.append(ent)
    if tinjau is not None:
        tinjau += rgss_tinjau_scripts(pr)
    if SET.get("mv_pilah_lokal", True) and not rgss_pakai_ruby():
        try:
            lokal = rgss_isi_event(pr, [os.path.basename(j["src"]) for j in jobs]) + rgss_skrip_ekstrak(pr)
        except Exception:
            catat_galat_diam()
            lokal = []
        if lokal:
            print(f"  {len(lokal)} teks tampil dari skrip game dan skrip event.")
            entries += lokal
            if tinjau is not None:
                sudah = {(e["file"].lower(), e["original"]) for e in lokal}
                tinjau[:] = [e for e in tinjau if (e["file"].lower(), e["original"]) not in sudah or e["kind"] == "komentar"]
    entries = penanda_saring(entries, tinjau, PENANDA_GAME["kenal"])
    pr.tinjau_baru = tinjau
    return entries


def rgss_inject(pr, entries, lap):
    data_dir = ci(pr.root, "data")
    per_file = {}
    # file sensitif: kembalikan ke asli (bila pernah disuntik versi lama) dan jangan disentuh lagi
    for n in rgss_urutan_file(data_dir, {"VXAce": ".rvdata2", "VX": ".rvdata", "XP": ".rxdata"}[pr.varian]):
        if file_dilewati(n):
            tujuan = os.path.join(data_dir, n)
            asli = pr._dest(tujuan)
            if os.path.exists(asli):
                shutil.copy2(asli, tujuan)
    skrip, isi, nama_ikut = [], {}, []
    n_pulih = 0
    daftar, selaras = [], {}
    for e in penanda_siapkan(pr, list(entries) + tinjau_siap_inject(pr, KODE_RPGM, lap), lap):
        if file_dilewati(e["file"]) or e["file"].lower().startswith("scripts.") and not e["path"].startswith("skrip/"):
            continue
        tl = terjemahan_valid(e, KODE_RPGM, lap)
        if tl is not None:
            daftar.append((e, tl))
    if not rgss_pakai_ruby():                               # nama yang dicocokkan persis oleh skrip/event: satu terjemahan di semua tempat
        daftar, selaras = kunci_selaras_rgss(pr, daftar, lap)
    for e, tl in daftar:
        if e["path"].startswith("skrip/"):
            skrip.append((e, tl))
            continue
        if "/script_lit/" in e["path"]:
            isi.setdefault(e["file"], []).append((e, tl))
            continue
        if e.get("ikut"):
            nama_ikut.append((e, tl))
        if e.get("kind") == "dialog" and e["path"].endswith("/dialogue"):
            tl = "\n".join(b for k in kotak_dialog(e, tl, lebar_untuk(e), int(SET.get("maks_baris_kotak") or 0)) for b in k)
        elif e.get("kind") == "dialog" and e["path"].endswith("/scroll"):
            tl = bungkus_gulir(tl, lebar_untuk(e))
        elif RE_DESKRIPSI.search(e["path"]):
            tl = bungkus_deskripsi(tl)
        asli = e["original"]
        if e["path"].endswith("/comment"):                  # penanda yang dibaca skrip harus sama persis dengan aslinya
            asli = komentar_utuh(e, asli)
            tl, keadaan = penanda_pastikan(asli, komentar_utuh(e, tl), PENANDA_GAME["kenal"])
            if keadaan == "batal":
                lap.lewati(e, "penanda skrip di komentar ini tidak bisa dipastikan: komentar asli dipakai")
                continue
            n_pulih += keadaan == "pulih"
        per_file.setdefault(e["file"], {})[e["path"]] = [asli, tl]
    if n_pulih:
        print(f"  {n_pulih} komentar event: penanda skrip dikembalikan persis seperti aslinya.")
    ikut, batal = peta_ikut(nama_ikut, lap)
    for e, _ in nama_ikut:
        if id(e) in batal:
            per_file.get(e["file"], {}).pop(e["path"], None)
    jobs, sementara = [], []
    for nama in rgss_urutan_file(data_dir, {"VXAce": ".rvdata2", "VX": ".rvdata", "XP": ".rxdata"}[pr.varian]) if ikut else sorted(set(per_file) | set(isi)):
        if file_dilewati(nama):
            continue
        tujuan, tl = os.path.join(data_dir, nama), per_file.get(nama) or {}
        sumber = pr.cadangkan(tujuan)
        if ikut or isi.get(nama):                           # literal skrip event dan rujukan nama ditukar lebih dulu (jumlah perintah tetap)
            try:
                obj = rgss_muat(sumber)
                if rgss_terapkan_isi(obj, isi.get(nama) or [], lap, ikut):
                    sumber = os.path.join(pr.kerja, "_isi_" + nama)
                    rgss_tulis(sumber, obj)
                    sementara.append(sumber)
                elif not tl:
                    if os.path.exists(pr._dest(tujuan)):
                        shutil.copy2(pr._dest(tujuan), tujuan)
                    continue
            except Exception:
                catat_galat_diam()
                if not tl:
                    continue                                # terkunci/rusak: dibiarkan
        jobs.append({"src": sumber, "dst": tujuan, "tl": tl})
    n_skrip = 0
    if skrip or any(s in kunci_kode_rgss(pr)["semua"] for s in selaras):
        try:
            n_skrip = 1 if rgss_skrip_inject(pr, skrip, lap, selaras) else 0
        except Exception as ex:
            print(f"[GAGAL] Scripts: {ex.__class__.__name__}: {str(ex)[:120]}")
    if not jobs:
        return n_skrip + (rgss_selaras_berkas(pr, selaras) if selaras else 0)
    hasil = jalankan_ruby(pr, {"mode": "inject", "xp": pr.varian == "XP", "maks": SET["maks_baris_kotak"], "jobs": jobs, "ekstra": bool(SET.get("rgss_skrip_teks")) or SET.get("ekstrak_tinjau", True)})
    for er in hasil["errors"]:
        print(f"[GAGAL] {er}")
    lap.dipakai += hasil["dipakai"]
    for f in sementara:
        try:
            os.remove(f)
        except OSError:
            pass
    if selaras:
        rgss_selaras_berkas(pr, selaras, {j["dst"] for j in jobs})
    return len(jobs) - len(hasil["errors"]) + n_skrip


