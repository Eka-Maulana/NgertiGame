extends Node
var n = 0
func _ev(jenis, idx, pos, tekan=true):
	var e
	if jenis == "t":
		e = InputEventScreenTouch.new()
		e.pressed = tekan
	else:
		e = InputEventScreenDrag.new()
	e.index = idx
	e.position = pos
	return e
func _process(_d):
	n += 1
	if n == 8:
		print("GAMBAR_SELESAI")
		get_tree().quit()
	if n != 3:
		return
	var p = get_node("/root/NgertiPad")
	p.tampil = true
	p.ukuran_layar = Vector2(1280, 720)
	print("tombol=", p.tombol.size(), " layar=", p.ukuran_layar)
	var a = -1
	for i in range(p.tombol.size()):
		if str(p.tombol[i]["t"]["id"]) == "a":
			a = i
	var pa = p._pusat(p.tombol[a]["t"])
	p._input(_ev("t", 0, pa))
	print("accept=", Input.is_action_pressed("ui_accept"))
	p._input(_ev("t", 0, pa, false))
	print("accept_lepas=", not Input.is_action_pressed("ui_accept"))
	var rb = p._kotak_bar()
	var h = rb.size.y
	p._input(_ev("t", 1, rb.position + Vector2(h * 2, h * 0.5)))
	print("atur=", p.mode_atur)
	var k = p._kotak_sel(4).position + p._kotak_sel(0).size * 0.5
	p._input(_ev("t", 2, k))
	p._input(_ev("t", 2, k, false))
	print("tambah=", p.tombol.size(), " pilih=", p.pilih, " fungsi=", p.tombol[p.pilih]["fungsi"])
	for j in range(4):
		p._input(_ev("t", 2, p._kotak_sel(5).position + p._kotak_sel(0).size * 0.5))
	print("ganti=", p.tombol[p.pilih]["fungsi"], " label=", p.tombol[p.pilih]["t"]["label"])
	var c = p._pusat(p.tombol[p.pilih]["t"])
	p._input(_ev("t", 3, c))
	p._input(_ev("d", 3, c + Vector2(100, 50)))
	p._input(_ev("t", 3, c + Vector2(100, 50), false))
	print("geser=", p.tombol[p.pilih]["t"]["x"], ",", p.tombol[p.pilih]["t"]["y"])
	p._input(_ev("t", 4, p._kotak_sel(1).position + p._kotak_sel(0).size * 0.5))
	print("ukuran=", p.tata["ukuran"])
	p._input(_ev("t", 4, p._kotak_sel(8).position + p._kotak_sel(0).size * 0.5))
	print("selesai=", not p.mode_atur)
	p._input(_ev("t", 5, rb.position + Vector2(h * 0.5, h * 0.5)))
	p._input(_ev("d", 5, rb.position + Vector2(h * 0.5, h * 0.5) + Vector2(0, 200)))
	p._input(_ev("t", 5, rb.position + Vector2(h * 0.5, 200), false))
	print("bar=", p.bar)
	var i2 = p.tombol.size() - 1
	p._atur(i2, true)
	p._atur(i2, false)
	p.tombol[i2]["fungsi"] = "gulir:4"
	p._atur(i2, true)
	p._process(0.2)
	p.ukuran_layar = Vector2(1280, 720)
	p._atur(i2, false)
	rb = p._kotak_bar()
	p._input(_ev("t", 6, rb.position + Vector2(h * 5, h * 0.5)))
	print("tampil=", p.tampil)
	print("simpan=", p._baca_teks(p.SIMPAN))
	var q = load("res://ngerti_pad.gd").new()
	q._muat()
	q._siapkan_tombol()
	print("muat_ulang=", q.tombol.size(), " ukuran=", q.tata["ukuran"], " bar=", q.bar)
	q.free()
	p._jalankan_sel("reset")
	print("reset=", p.tombol.size())
	
	p.mode_atur = true
	p.pilih = 0
	p._gambar_ulang()
	print("UJI_OK")
	if n == 3:
		return

