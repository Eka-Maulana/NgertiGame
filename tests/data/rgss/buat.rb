# Pembuat data contoh tests/data/rgss (butuh Ruby). Pakai: ruby buat.rb <folder> [vxa|xp] [sjis]
# coding: utf-8
require 'zlib'
module RPG; end
class Table; def initialize(b); @b=b; end; def _dump(l); @b; end; def self._load(s); new(s); end; end
class Color; def initialize(b); @b=b; end; def _dump(l); @b; end; def self._load(s); new(s); end; end
def kelas(n)
  bag = n.split('::'); induk = Object
  bag.each { |p| induk.const_set(p, Class.new) unless induk.const_defined?(p, false); induk = induk.const_get(p, false) }
  induk
end
%w[RPG::EventCommand RPG::Event RPG::Event::Page RPG::Map RPG::CommonEvent RPG::Actor RPG::Item RPG::System RPG::System::Terms RPG::MapInfo RPG::Troop RPG::Troop::Page RPG::BGM RPG::Skill].each { |n| kelas(n) }
def o(k, h); x = k.allocate; h.each { |a, v| x.instance_variable_set("@#{a}", v) }; x; end
def c(code, ind, par); o(RPG::EventCommand, code: code, indent: ind, parameters: par); end
xp = ARGV[1] == 'xp'
sj = ARGV[2] == 'sjis'
enc = ->(s) { sj ? s.encode('Shift_JIS').force_encoding('ASCII-8BIT') : xp ? s.dup.force_encoding('ASCII-8BIT') : s }
dir = ARGV[0]; ext = xp ? 'rxdata' : 'rvdata2'
bgm = o(RPG::BGM, name: enc.("Town"), volume: 100, pitch: 100)
list = [
  c(101, 0, xp ? [enc.("勇者「こんにちは」")] : [enc.("Actor1"), 0, 0, 2]),
  c(401, 0, [enc.("こんにちは、旅人さん。")]), c(401, 0, [enc.("今日はいい天気ですね。")]),
  c(102, 0, [[enc.("はい"), enc.("いいえ")], 2]), c(402, 0, [0, enc.("はい")]), c(401, 1, [enc.("ありがとう！")]), c(0, 1, []),
  c(402, 0, [1, enc.("いいえ")]), c(0, 1, []), c(404, 0, []),
  c(105, 0, [2, false]), c(405, 0, [enc.("長い物語の始まり。")]), c(405, 0, [enc.("世界は闇に包まれた。")]),
  c(108, 0, [enc.("ここは村の入口だ")]), c(408, 0, [enc.("二行目のコメント")]),
  c(108, 0, [enc.("<タグ>")]),
  c(355, 0, [enc.("$game_message.texts.push(\"魔法の言葉\")")]), c(655, 0, [enc.("x = '別の文字列'")]),
  c(320, 0, [1, enc.("新しい名前")]),
  c(122, 0, [1, 1, 0, 4, enc.("rand(10)")]),
  c(101, 0, xp ? [enc.("1行目")] : [enc.(""), 0, 0, 2]),
  c(401, 0, [enc.("顔なしの台詞")]),
  c(0, 0, [])
]
page = o(RPG::Event::Page, list: list, condition: nil, trigger: 0)
ev = o(RPG::Event, id: 1, name: enc.("EV001"), x: 3, y: 4, pages: [page])
map = o(RPG::Map, display_name: enc.("始まりの村"), width: 20, height: 15, bgm: bgm, events: {1 => ev}, data: Table.new("\x01\x02\x03\x00\xff" * 4), note: enc.("<note: 村>"))
File.binwrite("#{dir}/Map001.#{ext}", Marshal.dump(map))
ce = o(RPG::CommonEvent, id: 1, name: enc.("共通"), trigger: 0, list: [c(101, 0, xp ? [enc.("共通の台詞")] : [enc.(""), 0, 0, 2]), c(401, 0, [enc.("共通の台詞")]), c(0, 0, [])])
File.binwrite("#{dir}/CommonEvents.#{ext}", Marshal.dump([nil, ce]))
actors = [nil, o(RPG::Actor, id: 1, name: enc.("アレックス"), nickname: enc.("勇者"), description: enc.("勇敢な若者。\n村を守る。"), note: enc.(""), face_name: enc.("Actor1"), exp_basis: 30, weight: 1.5)]
File.binwrite("#{dir}/Actors.#{ext}", Marshal.dump(actors))
items = [nil, o(RPG::Item, id: 1, name: enc.("ポーション"), description: enc.("HPを回復する"), note: enc.("<回復>"), price: 50), o(RPG::Item, id: 2, name: enc.("123"), description: enc.("  "), note: enc.(""), price: 1.25)]
File.binwrite("#{dir}/Items.#{ext}", Marshal.dump(items))
terms = o(RPG::System::Terms, basic: [enc.("レベル"), enc.("Lv")], commands: [enc.("戦う"), enc.("逃げる")], params: [enc.("最大HP")])
sys = o(RPG::System, game_title: enc.("テストゲーム"), currency_unit: enc.("G"), terms: terms, elements: [nil, enc.("炎")], switches: [nil, enc.("スイッチ")], window_tone: Color.new("abcd"))
File.binwrite("#{dir}/System.#{ext}", Marshal.dump(sys))
mi = { 1 => o(RPG::MapInfo, name: enc.("村"), parent_id: 0, order: 1) }
File.binwrite("#{dir}/MapInfos.#{ext}", Marshal.dump(mi))
tr = o(RPG::Troop, id: 1, name: enc.("スライム*2"), pages: [o(RPG::Troop::Page, list: [c(101, 0, xp ? [enc.("戦闘")] : [enc.(""), 0, 0, 2]), c(401, 0, [enc.("戦闘開始！")]), c(0, 0, [])])])
File.binwrite("#{dir}/Troops.#{ext}", Marshal.dump([nil, tr]))
sc = [[1, enc.("メイン"), Zlib::Deflate.deflate("p \"スクリプトの文字列\"\nx = 'ok'")]]
File.binwrite("#{dir}/Scripts.#{ext}", Marshal.dump(sc))
