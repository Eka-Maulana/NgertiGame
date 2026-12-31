# coding: utf-8
# Mesin tiruan kecil untuk tests/tes_perilaku_rgss.py. "buat" menulis game sintetis XP/VX/VX Ace dari spesifikasi JSON; "jalan"
# menjalankan skrip Ruby buatan tes itu sendiri di data game dan mencetak apa yang TERJADI.
# Pakai: ruby perilaku_rgss.rb buat <daftar.json> | ruby perilaku_rgss.rb jalan <folder game> [folder game ...]
require 'zlib'; require 'json'
def kelas(n)
  bag = n.split('::'); induk = Object
  bag.each { |p| induk.const_set(p, Class.new { attr_accessor :id, :name, :note, :description, :nickname, :list, :pages, :events, :display_name, :elements, :switches, :variables, :skill_types, :code, :parameters, :indent, :game_title }) unless induk.const_defined?(p, false); induk = induk.const_get(p, false) }
end
module RPG; end
%w[RPG::EventCommand RPG::Event RPG::Event::Page RPG::Map RPG::CommonEvent RPG::Actor RPG::Item RPG::System RPG::MapInfo].each { |n| kelas(n) }
def o(k, h); x = k.allocate; h.each { |a, v| x.instance_variable_set("@#{a}", v) }; x; end
if ARGV[0] == 'buat'
  JSON.parse(File.read(ARGV[1], encoding: 'UTF-8')).each do |s|
    ext, lama = { 'VXAce' => 'rvdata2', 'VX' => 'rvdata', 'XP' => 'rxdata' }[s['varian']], s['varian'] != 'VXAce'
    b = ->(x) { x.is_a?(String) ? (lama ? x.dup.force_encoding('ASCII-8BIT') : x) : x.is_a?(Array) ? x.map(&b) : x }
    tulis = ->(n, d) { File.binwrite("#{s['dir']}/#{n}.#{ext}", Marshal.dump(d)) }
    list = s['event'].map { |c| o(RPG::EventCommand, code: c[0], indent: 0, parameters: b[c[1]]) }
    ev = o(RPG::Event, id: 1, name: b['EV001'], pages: [o(RPG::Event::Page, list: list)])
    map = { events: { 1 => ev } }
    map.update(display_name: '迷いの森', note: '') if s['varian'] == 'VXAce'
    tulis['Map001', o(RPG::Map, map)]
    tulis['MapInfos', { 1 => o(RPG::MapInfo, name: b['迷いの森']) }]
    tulis['CommonEvents', [nil, o(RPG::CommonEvent, id: 1, name: b['オープニング処理'], list: [o(RPG::EventCommand, code: 0, indent: 0, parameters: [])])]]
    a = { id: 1, name: b['アキラ'] }; a.update(note: '', nickname: '', description: '') if s['varian'] == 'VXAce'
    tulis['Actors', [nil, o(RPG::Actor, a)]]
    tulis['Items', [nil] + s['barang'].each_with_index.map { |(n, d, nt), i| h = { id: i + 1, name: b[n], description: b[d] }; h[:note] = b[nt] unless s['varian'] == 'XP'; o(RPG::Item, h) }]
    sys = { game_title: b['森の物語'], elements: b[[nil, '火炎', '氷結']], switches: b[[nil, '扉が開いた']], variables: [nil, nil] }
    sys[:skill_types] = ['', '魔法', '必殺技'] if s['varian'] == 'VXAce'
    tulis['System', o(RPG::System, sys)]
    tulis['Scripts', [[1, b['Uji'], Zlib::Deflate.deflate(s['kode'])]]]
  end
  exit
end
class Objek; attr_accessor :name; end
class Berhenti < StandardError; end
class Game_Interpreter
  attr_reader :comments
  def jalan(list)
    @list, @index = list, 0
    while @index < @list.size
      @params = @list[@index].parameters
      m = "command_#{@list[@index].code}"
      send(m) if respond_to?(m)
      @index += 1
    end
  end
  def lanjut(kode)
    r = [@params[0]]
    while @list[@index + 1] && @list[@index + 1].code == kode
      @index += 1; r << @list[@index].parameters[0]
    end
    r
  end
  def command_101
    @params = [@params[0]]
    r = $xp ? lanjut(401) : (lanjut(401)[1..-1] || [])
    pesan(r.join("\n"))
  end
  def command_102; pilihan(@params[0].dup); end
  def command_108; @comments = lanjut(408); komentar; end
  def command_111
    r = @params[0] == 12 ? !!eval(@params[1]) : @params[0] == 4 && @params[2] == 1 ? $game_actors[@params[1]].name == @params[3] : false
    catat('syarat', r)
  end
  def command_122; $game_variables[@params[0]] = eval(@params[4]) if @params[3] == 4; end
  def command_320; $game_actors[@params[0]].name = @params[1]; end
  def command_355; eval(lanjut(655).join("\n")); end
  def pesan(t); end
  def pilihan(p); end
  def komentar; end
end
def catat(j, n = 1); $hasil << [j, n]; end
def tampil(t); $hasil << ['tampil', t.to_s =~ /[\u3040-\u30ff\u3400-\u9fff]/ ? t.to_s : '']; end
def ada(d, n); File.exist?("#{$dir}/Graphics/#{d}/#{n}.png"); end
def utf(x, seen = {})
  return x if seen[x.object_id]
  seen[x.object_id] = true
  case x
  when String then x.force_encoding('UTF-8') unless x.frozen?
  when Array then x.each { |y| utf(y, seen) }
  when Hash then x.each_value { |y| utf(y, seen) }
  else x.instance_variables.each { |v| utf(x.instance_variable_get(v), seen) } unless x.nil? || x.is_a?(Numeric) || x == true || x == false || x.is_a?(Symbol)
  end
  x
end
puts(ARGV[1..-1].map do |dir|
  baca, tulis = IO.pipe
  pid = fork do                                           # tiap game di proses sendiri: skripnya boleh mengubah kelas mesin
    baca.close
    $dir, $hasil = dir, []
    ext = Dir["#{dir}/Data/Map001.*"][0][/[^.]+$/]; $xp = ext == 'rxdata'
    muat = ->(n) { utf(Marshal.load(File.binread("#{dir}/Data/#{n}.#{ext}"))) }
    $data_items, $data_system, $data_mapinfos, $data_common_events, $map = muat['Items'], muat['System'], muat['MapInfos'], muat['CommonEvents'], muat['Map001']
    $game_variables, $game_switches = Hash.new(0), {}
    $game_actors = muat['Actors'].map { |a| a && (x = Objek.new; x.name = a.name; x) }
    begin
      Marshal.load(File.binread("#{dir}/Data/Scripts.#{ext}")).each { |s| eval(Zlib::Inflate.inflate(s[2]).force_encoding('UTF-8'), TOPLEVEL_BINDING) }
      $map.events.each_value { |e| Game_Interpreter.new.jalan(e.pages[0].list) }
      tulis.write(JSON.generate($hasil))
    rescue Exception => e
      tulis.write("GALAT #{e.class} #{e.message[0, 200]}")
    end
    tulis.close; exit!(0)
  end
  tulis.close; r = baca.read; Process.wait(pid); r
end)
