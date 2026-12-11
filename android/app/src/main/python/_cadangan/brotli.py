"""Cadangan untuk paket brotli: hanya dipakai bundle WebGL (jarang di Android)."""


class error(Exception):
    pass


def decompress(data):
    raise error("Bundle berkompresi Brotli (WebGL) belum didukung di aplikasi Android. Pakai versi Termux/PC.")


def compress(data, *a, **k):
    raise error("Kompresi Brotli belum didukung di aplikasi Android.")
