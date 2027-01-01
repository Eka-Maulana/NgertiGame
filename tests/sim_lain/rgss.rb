# Dipakai sim_ekstraksi (RPG Maker XP/VX/VX Ace): membuat data game dengan Marshal Ruby asli, dan membacanya lagi sesudah Inject.
require 'json'
require 'zlib'
class Table
  attr_accessor :d
  def self._load(s); t = allocate; t.d = s; t; end
  def _dump(_lv); @d; end
end
class Tone < Table; end
class Color < Table; end
module RPG; end
def kelas(nama)
  nama.split('::').inject(Object) { |m, n| m.const_defined?(n, false) ? m.const_get(n, false) : m.const_set(n, Class.new) }
end
def bangun(o, enc)
  case o
  when String then enc == 'polos' ? o.encode('UTF-8').b : o.encode(enc)
  when Array then o.map { |x| bangun(x, enc) }
  when Hash
    if o['#h'] then o['#h'].map { |k, v| [bangun(k, enc), bangun(v, enc)] }.to_h
    elsif o['#t'] then t = Table.allocate; t.d = [o['#t']].pack('H*'); t
    elsif o['#sym'] then o['#sym'].to_sym
    elsif o['#k']
      x = kelas(o['#k']).allocate
      o.each { |k, v| x.instance_variable_set('@' + k, bangun(v, enc)) unless k == '#k' }
      x
    else raise "?" end
  else o end
end
def teks(s)
  s = s.dup
  if s.encoding == Encoding::BINARY || !s.valid_encoding?
    s.force_encoding('UTF-8')
    s = s.force_encoding('Windows-31J') unless s.valid_encoding?
  end
  s.encode('UTF-8', invalid: :replace, undef: :replace)
end
def jalan(o, j, out)
  case o
  when String then out[j] = teks(o)
  when Table then out[j] = '#t' + o.d.unpack1('H*')
  when Array then o.each_with_index { |x, i| jalan(x, "#{j}/#{i}", out) }
  when Hash then o.each { |k, v| jalan(v, "#{j}/#{k}", out) }
  when Integer, Float, true, false, nil, Symbol then out[j] = o.inspect
  else
    if o.instance_variable_defined?(:@list) && o.instance_variable_get(:@list).is_a?(Array)
      daftar(o.instance_variable_get(:@list), "#{j}/list", out)
    end
    o.instance_variables.each { |iv| jalan(o.instance_variable_get(iv), "#{j}/#{iv}", out) unless iv == :@list }
  end
end
def daftar(l, j, out)
  c = l.map { |x| [x.instance_variable_get(:@code), x.instance_variable_get(:@parameters)] }
  i = n = 0
  lanjut = { 101 => 401, 105 => 405, 108 => 408, 355 => 655 }
  while i < c.size
    k, p = c[i]
    if lanjut[k]
      satu = p[0].is_a?(String) && p.size == 1      # XP: baris pertama ada di 101 sendiri
      b = (k == 108 || k == 355 || satu) ? [teks(p[0])] : []
      kep = p
      i += 1
      while i < c.size && (c[i][0] == lanjut[k] || (k == 101 && !b.empty? && c[i][0] == 101 && (satu || c[i][1] == kep)))
        b << teks(c[i][1][0]) if c[i][0] == lanjut[k] || satu
        i += 1
      end
      jalan(kep, "#{j}/#{n}/kepala", out) unless k == 108 || k == 355 || satu
      out["#{j}/#{n}/isi"] = b.join("\n")
    else
      jalan([k] + p, "#{j}/#{n}", out)
      i += 1
    end
    n += 1
  end
end
if ARGV[0] == 'buat'
  spek = JSON.parse(File.read(ARGV[1], encoding: 'UTF-8'))
  spek['berkas'].each do |rel, o|
    isi = if o.is_a?(Hash) && o['#skrip']
      o['#skrip'].each_with_index.map { |(nm, kode), i| [i * 7 + 11, spek['enc'] == 'polos' ? nm.b : nm, Zlib::Deflate.deflate(kode)] }
    else bangun(o, spek['enc']) end
    File.binwrite(File.join(ARGV[2], rel), Marshal.dump(isi))
  end
else
  out = {}
  Dir.children(ARGV[1]).sort.each do |f|
    next unless f =~ /\.r[vx]data2?\z/
    b = File.binread(File.join(ARGV[1], f))
    begin
      o = Marshal.load(b)
    rescue ArgumentError => e
      raise unless e.message =~ /undefined class\/module (\S+)/
      kelas($1.chomp('::'))
      retry
    end
    if f =~ /\AScripts/
      o.each_with_index do |s, i|
        kode = Zlib::Inflate.inflate(s[2]).force_encoding('UTF-8')
        out["#{f}/#{i}/nama"] = teks(s[1])
        kode.split("\n", -1).each_with_index { |b, k| out["#{f}/#{i}/#{k}"] = b }
        syn = RubyVM::InstructionSequence.compile(kode) rescue (out["#{f}/#{i}/sintaks"] = 'rusak')
      end
    else jalan(o, f, out) end
  end
  File.write(ARGV[2], JSON.generate(out))
end
