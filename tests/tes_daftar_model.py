"""Uji pembaruan daftar model: model usang dibuang dari pengaturan tersimpan, daftar bawaan lama diganti bawaan baru,
ID Cloudflare yang salah dibetulkan, tabel peringkat & batas harian. Pakai: python tests/tes_daftar_model.py <folder>"""
import os, sys, shutil, json, io, contextlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P

D = P.DEFAULT
for m in D["model_gemini"] + D["model_groq"] + D["model_openrouter"]:
    assert m not in P.MODEL_USANG, m
assert not any(b in m for m in D["model_gemini"] for b in P.BERBAYAR), "model berbayar di daftar Gemini bawaan"
assert all(m.endswith(":free") for m in D["model_openrouter"])
print("  ok: daftar bawaan bebas model usang & berbayar")

# pengaturan lama: daftar bawaan lama -> diganti bawaan baru; daftar ubahan pengguna -> hanya model mati dibuang
lama = {"model_gemini": ["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.1-flash-lite-preview", "gemini-2.5-flash"],
        "model_groq": ["qwen/qwen3-32b", "model-saya/khusus", "openai/gpt-oss-120b"],
        "model_openrouter": ["deepseek/deepseek-chat-v3.1:free", "qwen/qwen3-235b-a22b:free"],
        "penyedia_lain": [{"nama": "Cloudflare", "base": "https://x/ai/v1", "keys": ["k" * 30],
                           "models": ["@cf/zai-org/glm-4.7-flash", "@cf/google/gemma-sea-lion-v4-27b-it"]}],
        "gemini_keys": ["A" * 39]}
P.simpan_json(P.FILE_SET, lama)
with contextlib.redirect_stdout(io.StringIO()) as o:
    P.muat_pengaturan()
assert "Daftar model diperbarui" in o.getvalue()
assert P.SET["model_gemini"] == D["model_gemini"], P.SET["model_gemini"]
assert P.SET["model_groq"] == ["model-saya/khusus", "openai/gpt-oss-120b"], P.SET["model_groq"]
assert P.SET["model_openrouter"] == D["model_openrouter"]
assert P.SET["penyedia_lain"][0]["models"][1] == "@cf/aisingapore/gemma-sea-lion-v4-27b-it"
tersimpan = json.load(open(P.FILE_SET, encoding="utf-8"))
assert tersimpan["model_gemini"] == D["model_gemini"] and tersimpan["gemini_keys"] == ["A" * 39]
with contextlib.redirect_stdout(io.StringIO()) as o:
    P.muat_pengaturan()
assert "Daftar model diperbarui" not in o.getvalue()          # kedua kali tidak berubah lagi
print("  ok: pengaturan lama dibersihkan sekali, key & ubahan pengguna tetap")

# tabel
assert P.batas_harian_ai("gemini", "gemini-3.8-flash") == 20
assert P.batas_harian_ai("gemini", "gemini-3.5-flash-lite") == 500
assert P.batas_harian_ai("gemini", "gemma-4-31b-it") == 14400
assert P.batas_harian_ai("openrouter", "qwen/qwen3.8-27b:free") == 50
assert P.batas_harian_ai("groq", "openai/gpt-oss-120b") == 500
assert P.skor_tabel("glm-5.3") > P.skor_tabel("glm-4.7-flash") > P.skor_tabel("gemma-4-26b-a4b-it")
assert P.skor_tabel("qwen/qwen3.8-27b:free") == 78 and P.skor_tabel("google/gemma-4-31b-it:free") == 66
assert P._or_layak("qwen/qwen3.8-27b:free") and not P._or_layak("nvidia/nemotron-3.5-content-safety:free")
print("  ok: peringkat & batas harian")
print("LULUS")
