"""Unity: AssetBundle (UnityFS/UnityWeb/UnityRaw) dan SerializedFile polos lewat UnityPy.

Di HP, UnityPy sudah dibundel di aplikasi (android/app/src/main/python/UnityPy). Di PC: pip install UnityPy.
Bundle dengan flag enkripsi (UnityCN/AssetBundle encryption) -> ENCRYPTED_UNSUPPORTED, diperiksa dari header
SEBELUM UnityPy dipanggil. Modul ini tidak pernah memasang kunci dekripsi UnityPy.
"""
from __future__ import annotations

import json
import os
import re

from ..archive_plain import safe_join
from ..models import Status
from .base import IntegrationResult, ToolIntegration

BUNDLE_SIGS = (b"UnityFS\0", b"UnityWeb\0", b"UnityRaw\0", b"UnityArchive\0")
SERIALIZED_NAMES = re.compile(r"^(globalgamemanagers|resources\.assets|sharedassets\d+\.assets|level\d+|"
                              r".+\.assets|.+\.bundle|.+\.unity3d|.+\.ab)$", re.I)


def _cstr(b: bytes, p: int) -> tuple[str, int]:
    z = b.index(b"\0", p)
    return b[p:z].decode("latin-1", "replace"), z + 1


def _ver_tuple(s: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", s)[:3])


def bundle_encrypted(head: bytes) -> bool | None:
    """True bila header UnityFS menandai enkripsi, False bila tidak, None bila bukan UnityFS.

    Aturan bit sama dengan UnityPy: versi Unity lama memakai 0x200, versi baru 0x1400.
    """
    if not head.startswith(b"UnityFS\0"):
        return None
    try:
        p = 8
        _fmt = int.from_bytes(head[p:p + 4], "big")
        p += 4
        _player, p = _cstr(head, p)
        revision, p = _cstr(head, p)
        p += 8 + 4 + 4                          # ukuran total, terkompresi, asli
        flags = int.from_bytes(head[p:p + 4], "big")
    except (ValueError, IndexError):
        return None
    v = _ver_tuple(revision)
    old = (not v or v < (2020,) or (v[0] == 2020 and v < (2020, 3, 34)) or (v[0] == 2021 and v < (2021, 3, 2))
           or (v[0] == 2022 and v < (2022, 1, 1)))
    return bool(flags & (0x200 if old else 0x1400))


class UnityIntegration(ToolIntegration):
    name = "unity"
    defaults = {"types": ["TextAsset", "MonoBehaviour"], "max_objects": 200000}

    def dependency(self):
        try:
            import UnityPy  # noqa: F401
        except Exception:  # noqa: BLE001 - modul native yang gagal dimuat juga dianggap tidak ada
            return "UnityPy"
        return None

    def can_handle(self, path):
        try:
            with open(path, "rb") as f:
                head = f.read(16)
        except OSError:
            return False
        return head.startswith(BUNDLE_SIGS) or bool(SERIALIZED_NAMES.match(os.path.basename(path)))

    def _precheck(self, path) -> IntegrationResult | None:
        with open(path, "rb") as f:
            head = f.read(512)
        if bundle_encrypted(head):
            return IntegrationResult(Status.ENCRYPTED_UNSUPPORTED, self.name,
                                     message="AssetBundle ditandai terenkripsi; tidak diproses")
        return self.missing()

    def _load(self, path):
        import UnityPy
        try:
            return UnityPy.load(path), None
        except Exception as e:  # noqa: BLE001
            msg = str(e)
            if re.search(r"decrypt|encrypt|key", msg, re.I):
                return None, IntegrationResult(Status.ENCRYPTED_UNSUPPORTED, self.name,
                                               message=f"isi terenkripsi; tidak diproses ({msg[:120]})")
            return None, IntegrationResult(Status.CORRUPT, self.name, message=msg[:300])

    def _objects(self, env):
        types = set(self.config["types"])
        for i, obj in enumerate(env.objects):
            if i >= self.config["max_objects"]:
                break
            tname = getattr(obj.type, "name", str(obj.type))
            if tname in types:
                yield obj, tname

    def list(self, path):
        err = self._precheck(path)
        if err:
            return err
        env, err = self._load(path)
        if err:
            return err
        items = []
        for obj, tname in self._objects(env):
            name = ""
            try:
                name = obj.peek_name() if hasattr(obj, "peek_name") else getattr(obj.read(), "m_Name", "")
            except Exception:  # noqa: BLE001
                pass
            items.append({"path_id": obj.path_id, "type": tname, "name": name or ""})
        return IntegrationResult(Status.OK, self.name, items)

    def extract(self, path, out_dir):
        err = self._precheck(path)
        if err:
            return err
        env, err = self._load(path)
        if err:
            return err
        files, skipped = [], 0
        for obj, tname in self._objects(env):
            try:
                if tname == "TextAsset":
                    data = obj.read()
                    name = getattr(data, "m_Name", "") or str(obj.path_id)
                    raw = data.m_Script
                    raw = raw.encode("utf-8", "surrogateescape") if isinstance(raw, str) else bytes(raw)
                    rel = f"TextAsset/{_safe(name)}_{obj.path_id}.txt"
                else:
                    tree = obj.read_typetree()
                    name = tree.get("m_Name", "") if isinstance(tree, dict) else ""
                    raw = json.dumps(tree, ensure_ascii=False, indent=1, default=str).encode("utf-8")
                    rel = f"{tname}/{_safe(name) or tname}_{obj.path_id}.json"
            except Exception:  # noqa: BLE001 - mis. MonoBehaviour tanpa typetree (IL2CPP)
                skipped += 1
                continue
            dst = safe_join(out_dir, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "wb") as f:
                f.write(raw)
            files.append(rel)
        st = Status.OK if not skipped else Status.PARTIAL
        msg = f"{skipped} objek tanpa typetree dilewati" if skipped else ""
        return IntegrationResult(st, self.name, files=files, message=msg)


def _safe(name: str) -> str:
    return re.sub(r"[^\w.\-]+", "_", name, flags=re.UNICODE)[:80].strip("._")
