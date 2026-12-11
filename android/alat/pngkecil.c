/*
 * pngkecil: pengecil PNG untuk aplikasi One Click Translate (Android).
 * Satu program, dua nama (dipilih dari nama berkas yang dijalankan):
 *   pngquant  --quality=MIN-MAX [--speed N] [--skip-if-larger] [--strip] [--force] --output OUT IN
 *             PNG 8-bit berpalet lewat libimagequant (mesin pngquant). Kode keluar: 0 ok, 98 tidak lebih kecil,
 *             99 kualitas di bawah MIN.
 *   optipng   [-quiet] [-oN] [-strip all] BERKAS
 *             Lossless: tulis ulang dengan jenis warna & filter terkecil (lodepng). Hanya ditimpa bila lebih kecil.
 * Hanya pilihan yang dipakai penerjemah.py yang didukung.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "lodepng.h"
#include "libimagequant.h"

static const char *nama_dasar(const char *p) {
    const char *s = strrchr(p, '/');
    return s ? s + 1 : p;
}

static int baca_berkas(const char *p, unsigned char **buf, size_t *n) {
    return lodepng_load_file(buf, n, p) ? -1 : 0;
}

static int tulis_berkas(const char *p, const unsigned char *buf, size_t n) {
    char tmp[4096];
    snprintf(tmp, sizeof tmp, "%s.tmp%d", p, (int)getpid());
    if (lodepng_save_file(buf, n, tmp)) return -1;
    if (rename(tmp, p)) { remove(tmp); return -1; }
    return 0;
}

/* encode terbaik dari beberapa strategi filter */
static int encode_terbaik(unsigned char **out, size_t *outn, const unsigned char *img, unsigned w, unsigned h,
                          const LodePNGColorMode *raw) {
    static const LodePNGFilterStrategy strat[] = {LFS_ZERO, LFS_MINSUM, LFS_ENTROPY, LFS_BRUTE_FORCE};
    int k, ok = 0;
    *out = NULL; *outn = 0;
    for (k = 0; k < 4; k++) {
        LodePNGState st;
        unsigned char *b = NULL; size_t n = 0;
        lodepng_state_init(&st);
        lodepng_color_mode_copy(&st.info_raw, raw);
        st.encoder.auto_convert = 1;
        st.encoder.filter_strategy = strat[k];
        st.encoder.zlibsettings.windowsize = 32768;
        st.encoder.add_id = 0;
        st.encoder.text_compression = 1;
        if (!lodepng_encode(&b, &n, img, w, h, &st) && (!ok || n < *outn)) {
            free(*out); *out = b; *outn = n; ok = 1;
        } else free(b);
        lodepng_state_cleanup(&st);
    }
    return ok ? 0 : -1;
}

static int mode_optipng(int argc, char **argv) {
    const char *berkas = NULL;
    int i;
    unsigned char *png = NULL, *img = NULL, *baru = NULL;
    size_t n = 0, nbaru = 0;
    unsigned w, h, e;
    LodePNGState st;
    for (i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "-strip")) { i++; continue; }
        if (argv[i][0] == '-') continue;
        berkas = argv[i];
    }
    if (!berkas) { fprintf(stderr, "optipng: berkas belum diberikan\n"); return 1; }
    if (baca_berkas(berkas, &png, &n)) { fprintf(stderr, "optipng: tidak bisa membaca %s\n", berkas); return 1; }
    lodepng_state_init(&st);
    st.decoder.color_convert = 0;              /* pertahankan format asli: tanpa kehilangan data */
    e = lodepng_decode(&img, &w, &h, &st, png, n);
    if (e) { fprintf(stderr, "optipng: %s\n", lodepng_error_text(e)); free(png); return 1; }
    if (encode_terbaik(&baru, &nbaru, img, w, h, &st.info_png.color)) { fprintf(stderr, "optipng: gagal encode\n"); return 1; }
    if (nbaru < n && tulis_berkas(berkas, baru, nbaru)) { fprintf(stderr, "optipng: gagal menulis\n"); return 1; }
    free(png); free(img); free(baru);
    lodepng_state_cleanup(&st);
    return 0;
}

static int mode_pngquant(int argc, char **argv) {
    int qmin = 0, qmax = 100, speed = 3, lewat_besar = 0, i;
    const char *masuk = NULL, *keluar = NULL;
    unsigned char *png = NULL, *rgba = NULL, *idx = NULL, *hasil = NULL;
    size_t n = 0, nh = 0;
    unsigned w, h, e;
    liq_attr *attr; liq_image *im; liq_result *res = NULL; liq_error le;
    const liq_palette *pal;
    LodePNGColorMode raw;
    for (i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!strncmp(a, "--quality=", 10)) sscanf(a + 10, "%d-%d", &qmin, &qmax);
        else if (!strcmp(a, "--speed") && i + 1 < argc) speed = atoi(argv[++i]);
        else if (!strncmp(a, "--speed=", 8)) speed = atoi(a + 8);
        else if (!strcmp(a, "--skip-if-larger")) lewat_besar = 1;
        else if (!strcmp(a, "--output") && i + 1 < argc) keluar = argv[++i];
        else if (!strcmp(a, "-o") && i + 1 < argc) keluar = argv[++i];
        else if (a[0] == '-') continue;
        else masuk = a;
    }
    if (!masuk || !keluar) { fprintf(stderr, "pngquant: perlu --output OUT dan berkas masukan\n"); return 1; }
    if (baca_berkas(masuk, &png, &n)) { fprintf(stderr, "pngquant: tidak bisa membaca %s\n", masuk); return 1; }
    e = lodepng_decode32(&rgba, &w, &h, png, n);
    if (e) { fprintf(stderr, "pngquant: %s\n", lodepng_error_text(e)); return 1; }
    attr = liq_attr_create();
    liq_set_quality(attr, qmin, qmax);
    liq_set_speed(attr, speed < 1 ? 1 : speed > 10 ? 10 : speed);
    im = liq_image_create_rgba(attr, rgba, (int)w, (int)h, 0);
    le = liq_image_quantize(im, attr, &res);
    if (le == LIQ_QUALITY_TOO_LOW) { fprintf(stderr, "pngquant: kualitas di bawah %d\n", qmin); return 99; }
    if (le != LIQ_OK) { fprintf(stderr, "pngquant: gagal kuantisasi (%d)\n", (int)le); return 1; }
    liq_set_dithering_level(res, 1.0f);
    idx = (unsigned char *)malloc((size_t)w * h);
    liq_write_remapped_image(res, im, idx, (size_t)w * h);
    pal = liq_get_palette(res);
    lodepng_color_mode_init(&raw);
    raw.colortype = LCT_PALETTE; raw.bitdepth = 8;
    for (i = 0; i < (int)pal->count; i++)
        lodepng_palette_add(&raw, pal->entries[i].r, pal->entries[i].g, pal->entries[i].b, pal->entries[i].a);
    if (encode_terbaik(&hasil, &nh, idx, w, h, &raw)) { fprintf(stderr, "pngquant: gagal encode\n"); return 1; }
    if (lewat_besar && nh >= n) { fprintf(stderr, "pngquant: hasil tidak lebih kecil\n"); return 98; }
    if (tulis_berkas(keluar, hasil, nh)) { fprintf(stderr, "pngquant: gagal menulis %s\n", keluar); return 1; }
    liq_result_destroy(res); liq_image_destroy(im); liq_attr_destroy(attr);
    lodepng_color_mode_cleanup(&raw);
    free(png); free(rgba); free(idx); free(hasil);
    return 0;
}

int main(int argc, char **argv) {
    const char *nm = nama_dasar(argv[0]);
    if (strstr(nm, "optipng")) return mode_optipng(argc, argv);
    return mode_pngquant(argc, argv);
}
