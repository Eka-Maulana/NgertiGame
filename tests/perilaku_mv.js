// Mesin tiruan kecil untuk tests/tes_perilaku_rpgm.py: menjalankan plugin buatan tes ini sendiri di satu game sintetis, lalu
// mencetak apa yang TERJADI (kotak muncul, gambar dipilih, pintu terbuka), bukan teksnya. Pakai: node perilaku_mv.js <folder game>
const fs = require("fs"), path = require("path"), vm = require("vm");
const g = process.argv[2], baca = f => JSON.parse(fs.readFileSync(path.join(g, "data", f), "utf8"));
const hasil = [], catat = (jenis, nilai) => hasil.push([jenis, nilai === undefined ? 1 : nilai]);
// teks yang dilihat pemain: setelah Inject tidak boleh ada huruf Jepang lagi
const tampil = t => hasil.push(["tampil", /[\u3040-\u30ff\u3400-\u9fff]/.test(String(t)) ? String(t) : ""]);
class Game_Interpreter {
  constructor(list) { this._list = list; this._index = 0; this._eventId = 1; }
  currentCommand() { return this._list[this._index]; }
  nextEventCode() { const c = this._list[this._index + 1]; return c ? c.code : 0; }
  jalan() {
    let n = 0;
    while (this._index < this._list.length && n++ < 5000) {
      const c = this.currentCommand(); this._params = c.parameters;
      const f = this["command" + c.code]; if (f) f.call(this, c.parameters);
      this._index++;
    }
  }
  command101(p) {
    const br = [];
    while (this.nextEventCode() === 401) { this._index++; br.push(this.currentCommand().parameters[0]); }
    if (this.nextEventCode() === 102) { this._index++; this.command102(this.currentCommand().parameters); }
    $gameMessage.pesan(br.join("\n"), p[4] || "");
  }
  command102(p) { $gameMessage.setChoices(p[0].slice()); }
  command108() {
    this._comments = [this.currentCommand().parameters[0]];
    while (this.nextEventCode() === 408) { this._index++; this._comments.push(this.currentCommand().parameters[0]); }
  }
  command111(p) {
    let r = false;
    if (p[0] === 12) r = !!vm.runInContext("(" + p[1] + ")", ctx);
    if (p[0] === 4 && p[2] === 1) r = $gameActors.actor(p[1]).name() === p[3];
    catat("syarat", r);
  }
  command122(p) { if (p[3] === 4) $gameVariables.setValue(p[0], vm.runInContext("(" + p[4] + ")", ctx)); }
  command320(p) { $gameActors.actor(p[0]).nama = p[1]; }
  command355() {
    let s = this.currentCommand().parameters[0];
    while (this.nextEventCode() === 655) { this._index++; s += "\n" + this.currentCommand().parameters[0]; }
    vm.runInContext("(function(){" + s + "\n})", ctx).call(this);
  }
  command356(p) { const a = p[0].split(" "); this.pluginCommand(a.shift(), a); }
  pluginCommand() {}
  command357(p) { const f = PluginManager._c[p[0] + ":" + p[1]]; if (f) f.call(this, p[3]); }
}
const $gameVariables = { d: {}, value(i) { return this.d[i] || 0; }, setValue(i, v) { this.d[i] = v; } };
const $gameSwitches = { d: {}, value(i) { return !!this.d[i]; }, setValue(i, v) { this.d[i] = v; catat("switch", i); } };
const $gameMessage = { pesan() {}, setChoices() {}, add() {} };
const muat = n => fs.existsSync(path.join(g, "data", n)) ? baca(n) : [];
const isi = { console: { log() {} }, catat, tampil, Game_Interpreter, $gameVariables, $gameSwitches, $gameMessage, JSON, Math, RegExp, Object, Array, String, Number };
for (const [k, f] of [["$dataItems", "Items.json"], ["$dataActors", "Actors.json"], ["$dataSystem", "System.json"], ["$dataMap", "Map001.json"], ["$dataMapInfos", "MapInfos.json"], ["$dataCommonEvents", "CommonEvents.json"], ["$dataSkills", "Skills.json"], ["$dataStates", "States.json"]]) isi[k] = muat(f);
const semua = Object.values(isi).filter(Array.isArray).concat([isi.$dataMap.events || []]);
for (const lst of semua) for (const o of lst) if (o && typeof o.note === "string") {        // DataManager.extractMetadata
  o.meta = {}; for (const m of o.note.matchAll(/<([^<>:]+)(:?)([^>]*)>/g)) o.meta[m[1]] = m[2] === ":" ? m[3] : true;
}
const $gameActors = { d: {}, actor(i) { return this.d[i] = this.d[i] || { nama: isi.$dataActors[i].name, name() { return this.nama; } }; } };
isi.$gameActors = $gameActors; isi.$gameMap = { displayName: () => isi.$dataMap.displayName };
isi.ada = (d, n) => fs.existsSync(path.join(g, "img", d, n + ".png"));
const awal = fs.readFileSync(path.join(g, "js", "plugins.js"), "utf8"), arr = JSON.parse(awal.slice(awal.indexOf("["), awal.lastIndexOf("]") + 1));
const PluginManager = { _c: {}, parameters: n => (arr.find(p => p.name === n) || { parameters: {} }).parameters, registerCommand(p, c, f) { this._c[p + ":" + c] = f; } };
isi.PluginManager = PluginManager; isi.$plugins = arr;
const ctx = vm.createContext(isi); ctx.window = ctx;
for (const p of arr) if (p.status) vm.runInContext(fs.readFileSync(path.join(g, "js", "plugins", p.name + ".js"), "utf8"), ctx, { filename: p.name });
for (const e of isi.$dataMap.events || []) if (e) for (const pg of e.pages) new Game_Interpreter(pg.list).jalan();
if (typeof ctx.selesai === "function") ctx.selesai();
console.log(JSON.stringify(hasil));
