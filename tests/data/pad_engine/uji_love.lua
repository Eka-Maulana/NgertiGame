local pad = require("ngerti_pad")
local log = {}
function love.keypressed(k) log[#log + 1] = "kp:" .. k end
function love.keyreleased(k) log[#log + 1] = "kr:" .. k end
function love.mousepressed(x, y, b) log[#log + 1] = "mp:" .. b end
function love.wheelmoved(x, y) log[#log + 1] = "wh:" .. y end
local n = 0
local function h(nama, ...) love.handlers[nama](...) end
function love.update(dt)
  n = n + 1
  if n == 2 then
    local u = pad.uji
    local w, hh = love.graphics.getDimensions()
    print("layar", w, hh, "tombol", #u.tombol())
    local a
    for i, t in ipairs(u.tombol()) do if t.id == "a" then a = t end end
    h("touchpressed", "j1", a.x * w, a.y * hh, 0, 0, 1)
    print("isDown z", love.keyboard.isDown("z"))
    h("touchreleased", "j1", a.x * w, a.y * hh, 0, 0, 1)
    local bx, by, bw, bh = u.kotak_bar()
    h("touchpressed", "j2", bx + bh * 2, by + bh * 0.5, 0, 0, 1)
    print("atur", pad.atur)
    local x, y, cw, ch = u.kotak_sel(5)
    h("touchpressed", "j3", x + 5, y + 5, 0, 0, 1)
    h("touchreleased", "j3", x + 5, y + 5, 0, 0, 1)
    print("tambah", #u.tombol(), pad.pilih, u.tombol()[pad.pilih].fungsi)
    x, y = u.kotak_sel(6)
    for j = 1, 3 do h("touchpressed", "j4", x + 5, y + 5, 0, 0, 1) end
    print("ganti", u.tombol()[pad.pilih].fungsi, u.tombol()[pad.pilih].label)
    local t = u.tombol()[pad.pilih]
    h("touchpressed", "j5", t.x * w, t.y * hh, 0, 0, 1)
    h("touchmoved", "j5", t.x * w + 100, t.y * hh + 50, 0, 0, 1)
    h("touchreleased", "j5", 0, 0, 0, 0, 1)
    print("geser", t.x, t.y)
    x, y = u.kotak_sel(9)
    h("touchpressed", "j6", x + 5, y + 5, 0, 0, 1)
    print("selesai", not pad.atur)
    h("touchpressed", "j7", t.x * w, t.y * hh, 0, 0, 1)
    h("touchreleased", "j7", t.x * w, t.y * hh, 0, 0, 1)
    print("isi", love.filesystem.read("ngerti_pad_atur.dat"):sub(1, 120))
    local tb = u.tombol()
    tb[#tb + 1] = {id = "c9", label = "M2", fungsi = "mouse:2", x = 0.3, y = 0.3}
    u.atur(#tb, true)
    u.atur(#tb, false)
    for i, q in ipairs(tb) do if q.fungsi == "gulir:1" then u.atur(i, true) end end
    pad.atur = true
    pad.pilih = 1
  elseif n == 30 then
    print("log", table.concat(log, " "))
    print("UJI_OK")
    love.event.quit()
  end
end
function love.draw() love.graphics.print("x", 1, 1) end
