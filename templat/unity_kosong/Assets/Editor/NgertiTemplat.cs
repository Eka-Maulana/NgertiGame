// NgertiGame: membangun "templat Unity" = APK proyek kosong (Mono, ARM) untuk menu Porting.
// Dijalankan oleh .github/workflows/templat-unity.yml lewat game-ci/unity-builder:
//   -executeMethod NgertiTemplat.Bangun -keluaran /github/workspace/hasil/templat.apk
// Skrip ini sengaja memakai refleksi untuk pengaturan yang berbeda antar versi Unity (2018.4 .. 6000.x),
// agar satu berkas bisa dipakai untuk semua versi.
using System;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

public static class NgertiTemplat
{
    const BindingFlags Statis = BindingFlags.Public | BindingFlags.Static;

    static string Argumen(string nama, string cadang)
    {
        string[] a = Environment.GetCommandLineArgs();
        for (int i = 0; i < a.Length - 1; i++)
            if (a[i] == nama) return a[i + 1];
        return cadang;
    }

    static void Catat(string s) { Debug.Log("[NgertiTemplat] " + s); Console.WriteLine("[NgertiTemplat] " + s); }

    /// Atur properti statis bila ada di versi Unity ini (nilai enum ditulis sebagai teks, mis. "Gradle").
    static void Atur(Type t, string nama, object nilai)
    {
        PropertyInfo p = t.GetProperty(nama, Statis);
        if (p == null || !p.CanWrite) { Catat(t.Name + "." + nama + " tidak ada (dilewati)"); return; }
        try
        {
            object v = nilai is string && p.PropertyType.IsEnum ? Enum.Parse(p.PropertyType, (string)nilai) : nilai;
            p.SetValue(null, v, null);
            Catat(t.Name + "." + nama + " = " + v);
        }
        catch (Exception e) { Catat(t.Name + "." + nama + " gagal: " + e.Message); }
    }

    /// Panggil metode statis (BuildTargetGroup.Android, nilai) bila ada; nilai enum ditulis sebagai teks.
    /// Lewat refleksi karena versi BuildTargetGroup ditandai usang di Unity 6.
    static bool Panggil(Type t, string nama, object nilai)
    {
        foreach (MethodInfo m in t.GetMethods(Statis))
        {
            if (m.Name != nama) continue;
            ParameterInfo[] ps = m.GetParameters();
            if (ps.Length != 2 || ps[0].ParameterType != typeof(BuildTargetGroup)) continue;
            Type tp = ps[1].ParameterType;
            if (tp.IsEnum != (nilai is string && tp != typeof(string))) continue;
            try
            {
                object v = tp.IsEnum ? Enum.Parse(tp, (string)nilai) : nilai;
                m.Invoke(null, new object[] { BuildTargetGroup.Android, v });
                Catat(nama + "(Android, " + v + ")");
                return true;
            }
            catch (Exception e) { Catat(nama + " gagal: " + e.Message); return false; }
        }
        Catat(nama + " tidak ada (dilewati)");
        return false;
    }

    static bool BangunSekali(string keluar)
    {
        BuildPlayerOptions o = new BuildPlayerOptions();
        o.scenes = new[] { "Assets/Kosong.unity" };
        o.locationPathName = keluar;
        o.target = BuildTarget.Android;
        o.options = BuildOptions.None;
        object hasil = BuildPipeline.BuildPlayer(o);          // string (lama) atau BuildReport (2018.1+)
        if (hasil is string) return string.IsNullOrEmpty((string)hasil) && File.Exists(keluar);
        if (hasil == null) return File.Exists(keluar);
        object ringkas = hasil.GetType().GetProperty("summary").GetValue(hasil, null);
        object res = ringkas.GetType().GetProperty("result").GetValue(ringkas, null);
        Catat("hasil build: " + res);
        return res.ToString() == "Succeeded" && File.Exists(keluar);
    }

    public static void Bangun()
    {
        try
        {
            string keluar = Path.GetFullPath(Argumen("-keluaran", "hasil/templat.apk"));
            Directory.CreateDirectory(Path.GetDirectoryName(keluar));
            Catat("Unity " + Application.unityVersion + " -> " + keluar);

            UnityEngine.SceneManagement.Scene sc = EditorSceneManager.NewScene(NewSceneSetup.DefaultGameObjects, NewSceneMode.Single);
            EditorSceneManager.SaveScene(sc, "Assets/Kosong.unity");

            PlayerSettings.companyName = "NgertiGame";
            PlayerSettings.productName = "Templat Unity";
            Panggil(typeof(PlayerSettings), "SetApplicationIdentifier", (object)"com.ngertigame.templatunity");
            if (!Panggil(typeof(PlayerSettings), "SetScriptingBackend", "Mono2x"))
                throw new Exception("Scripting Backend Mono tidak bisa dipilih");
            // Semua modul mesin & DLL harus utuh: game memakai bagian mesin yang tidak dipakai proyek kosong.
            Atur(typeof(PlayerSettings), "stripEngineCode", false);
            Atur(typeof(PlayerSettings), "strippingLevel", "Disabled");
            Panggil(typeof(PlayerSettings), "SetManagedStrippingLevel", "Disabled");
            Atur(typeof(PlayerSettings), "defaultInterfaceOrientation", "AutoRotation");
            Atur(typeof(EditorUserBuildSettings), "androidBuildSystem", "Gradle");
            Atur(typeof(EditorUserBuildSettings), "buildAppBundle", false);
            Atur(typeof(EditorUserBuildSettings), "exportAsGoogleAndroidProject", false);
            Atur(typeof(EditorUserBuildSettings), "development", false);

            Type android = typeof(PlayerSettings.Android);
            bool adaArsitektur = android.GetProperty("targetArchitectures", Statis) != null;
            bool ok = false;
            if (adaArsitektur)
            {
                // Mono di Android umumnya hanya ARMv7; versi Unity yang mendukung Mono ARM64 ikut dicoba lebih dulu.
                Atur(android, "targetArchitectures", "ARMv7, ARM64");
                try { ok = BangunSekali(keluar); } catch (Exception e) { Catat("ARMv7+ARM64 gagal: " + e.Message); }
                if (!ok)
                {
                    Catat("Ulang hanya ARMv7");
                    Atur(android, "targetArchitectures", "ARMv7");
                }
            }
            if (!ok) ok = BangunSekali(keluar);
            Catat(ok ? "SELESAI" : "GAGAL membangun templat");
            EditorApplication.Exit(ok ? 0 : 1);
        }
        catch (Exception e)
        {
            Catat("GAGAL: " + e);
            EditorApplication.Exit(1);
        }
    }
}
