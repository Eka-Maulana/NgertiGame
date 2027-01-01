// Alat uji: menserialisasi objek MonoBehaviour/ScriptableObject menurut aturan serialisasi Unity yang terdokumentasi, langsung dari
// tipe di DLL hasil kompilasi (System.Reflection.MetadataLoadContext), tanpa memakai pembaca NgertiGame. Dipakai simulasi saja.
// stdin: {managed, dll:[...], unity:[mayor,minor], objek:[{id, kelas:"asm|Nama.Lengkap", nama, nilai:{...}}]}
// stdout: {tipe:{kelas:[node...]}, ref:{kelas:[node...]}, objek:[{id, hex}]}
using System; using System.Collections.Generic; using System.IO; using System.Linq; using System.Reflection; using System.Text; using System.Text.Json;
class Tulis { public MemoryStream m = new(); public void I(int v) => m.Write(BitConverter.GetBytes(v)); public void B(byte[] b) => m.Write(b);
  public void Rata() { while (m.Length % 4 != 0) m.WriteByte(0); } public void S(string s) { var b = Encoding.UTF8.GetBytes(s ?? ""); I(b.Length); B(b); Rata(); } }
class Node { public int l; public string t, n; public int sz, v = 1; public int f; public int meta; }
static class Prog {
  static int mj, mn; const int RATA = 0x4000;
  static readonly Dictionary<string, (string, string, int)[]> Bawaan = new() {
    ["UnityEngine.Vector2"] = F("x","y"), ["UnityEngine.Vector3"] = F("x","y","z"), ["UnityEngine.Vector4"] = F("x","y","z","w"), ["UnityEngine.Quaternion"] = F("x","y","z","w"),
    ["UnityEngine.Color"] = F("r","g","b","a"), ["UnityEngine.Rect"] = F("x","y","width","height"),
    ["UnityEngine.Vector2Int"] = N("m_X","m_Y"), ["UnityEngine.Vector3Int"] = N("m_X","m_Y","m_Z"), ["UnityEngine.RectInt"] = N("m_XMin","m_YMin","m_Width","m_Height"),
    ["UnityEngine.RectOffset"] = N("m_Left","m_Right","m_Top","m_Bottom"), ["UnityEngine.Color32"] = new[]{("rgba","unsigned int",4)}, ["UnityEngine.LayerMask"] = new[]{("m_Bits","UInt32",4)},
    ["UnityEngine.Matrix4x4"] = F("e00","e01","e02","e03","e10","e11","e12","e13","e20","e21","e22","e23","e30","e31","e32","e33") };
  static (string, string, int)[] F(params string[] n) => n.Select(x => (x, "float", 4)).ToArray();
  static (string, string, int)[] N(params string[] n) => n.Select(x => (x, "int", 4)).ToArray();
  static readonly Dictionary<string, (string, int)> Prim = new() { ["System.Boolean"]=("UInt8",1), ["System.Byte"]=("UInt8",1), ["System.SByte"]=("SInt8",1), ["System.Char"]=("UInt16",2),
    ["System.Int16"]=("SInt16",2), ["System.UInt16"]=("UInt16",2), ["System.Int32"]=("int",4), ["System.UInt32"]=("unsigned int",4), ["System.Int64"]=("SInt64",8), ["System.UInt64"]=("UInt64",8),
    ["System.Single"]=("float",4), ["System.Double"]=("double",8) };
  static bool Atr(MemberInfo f, string n) => f.GetCustomAttributesData().Any(a => a.AttributeType.Name == n);
  static bool Turun(Type t, string n) { for (; t != null; t = t.BaseType) if (t.FullName == n) return true; return false; }
  static bool Sistem(Type t) { var a = t.Assembly.GetName().Name; return a == "mscorlib" || a == "netstandard" || a.StartsWith("System"); }
  static string Nm(Type t) => t.IsGenericType ? t.GetGenericTypeDefinition().FullName : t.FullName;
  // jenis: "p" primitif, "s" string, "r" PPtr, "b" bawaan, "a" larik, "o" objek, null = tidak diserialisasi
  static string Jenis(Type t, bool dalamLarik = false) {
    var n = Nm(t); if (n == null) return null;
    if (n == "System.String") return "s"; if (Prim.ContainsKey(n)) return "p";
    if (t.IsEnum) return "p";
    if (Bawaan.ContainsKey(n) || n is "UnityEngine.Bounds" or "UnityEngine.BoundsInt" or "UnityEngine.AnimationCurve" or "UnityEngine.Gradient") return "b";
    if (t.IsArray) return !dalamLarik && t.GetArrayRank() == 1 && Jenis(t.GetElementType(), true) != null ? "a" : null;
    if (n == "System.Collections.Generic.List`1") return !dalamLarik && Jenis(t.GetGenericArguments()[0], true) != null ? "a" : null;
    if (Turun(t, "UnityEngine.Object")) return "r";
    if (Sistem(t) || t.IsInterface || t.IsAbstract || t.IsPointer || Turun(t, "System.Delegate")) return null;
    if (t.IsGenericType && (mj < 2020)) return null;                                  // kelas generik baru didukung sejak 2020.1
    if ((t.Attributes & TypeAttributes.Serializable) == 0) return null;
    return "o"; }
  static IEnumerable<FieldInfo> Field(Type t) {
    var rantai = new List<Type>(); for (var x = t; x != null && x.FullName is not ("UnityEngine.MonoBehaviour" or "UnityEngine.ScriptableObject" or "System.Object" or "System.ValueType"); x = x.BaseType) rantai.Add(x);
    rantai.Reverse();
    foreach (var x in rantai) foreach (var f in x.GetFields(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly).OrderBy(f => f.MetadataToken)) {
      if (f.IsStatic || f.IsLiteral || f.IsInitOnly || (f.Attributes & FieldAttributes.NotSerialized) != 0) continue;
      bool sr = Atr(f, "SerializeReference"); if (!f.IsPublic && !Atr(f, "SerializeField") && !sr) continue;
      if (sr) { yield return f; continue; }
      if (Jenis(f.FieldType) != null) yield return f; } }
  static Node T(List<Node> o, int l, string t, string n, int sz, int meta = 0, int f = 0) { var x = new Node { l = l, t = t, n = n, sz = sz, meta = meta, f = f }; o.Add(x); return x; }
  static void NodeStr(List<Node> o, int l, string n) { T(o, l, "string", n, -1, 0x8000); T(o, l + 1, "Array", "Array", -1, RATA | 1, 1); T(o, l + 2, "int", "size", 4, 1); T(o, l + 2, "char", "data", 1, 1); }
  static void NodePPtr(List<Node> o, int l, string t, string n) { T(o, l, $"PPtr<{t}>", n, 12); T(o, l + 1, "int", "m_FileID", 4); T(o, l + 1, "SInt64", "m_PathID", 8); }
  static bool Ref(FieldInfo f) => Atr(f, "SerializeReference");
  static Type El(Type t) => t.IsArray ? t.GetElementType() : t.GetGenericArguments()[0];
  static void NodeTipe(List<Node> o, int l, Type t, string n, bool sr = false) {
    if (sr) { if (t.IsArray || Nm(t) == "System.Collections.Generic.List`1") { T(o, l, "vector", n, -1, 0x8000); T(o, l + 1, "Array", "Array", -1, RATA, 1); T(o, l + 2, "int", "size", 4); T(o, l + 2, "managedReference", "data", 8); T(o, l + 3, "SInt64", "rid", 8); }
      else { T(o, l, "managedReference", n, 8); T(o, l + 1, "SInt64", "rid", 8); } return; }
    var nm = Nm(t); switch (Jenis(t)) {
      case "s": NodeStr(o, l, n); return;
      case "p": { var (a, b) = Prim[t.IsEnum ? t.GetEnumUnderlyingType().FullName : nm]; T(o, l, a, n, b, b < 4 ? RATA : 0); return; }
      case "r": NodePPtr(o, l, "$" + t.Name, n); return;
      case "b":
        if (nm == "UnityEngine.Bounds") { T(o, l, "AABB", n, 24); foreach (var q in new[] { "m_Center", "m_Extent" }) { T(o, l + 1, "Vector3f", q, 12); foreach (var c in "xyz") T(o, l + 2, "float", c.ToString(), 4); } return; }
        if (nm == "UnityEngine.BoundsInt") { T(o, l, "BoundsInt", n, 24); foreach (var q in new[] { "m_Position", "m_Size" }) { T(o, l + 1, "int3_storage", q, 12); foreach (var c in "xyz") T(o, l + 2, "int", c.ToString(), 4); } return; }
        if (nm == "UnityEngine.AnimationCurve") { T(o, l, "AnimationCurve", n, -1); T(o, l + 1, "vector", "m_Curve", -1, 0x8000); T(o, l + 2, "Array", "Array", -1, RATA, 1); T(o, l + 3, "int", "size", 4); T(o, l + 3, "Keyframe", "data", 28);
          foreach (var (q, w) in new[] { ("time", "float"), ("value", "float"), ("inSlope", "float"), ("outSlope", "float"), ("weightedMode", "int"), ("inWeight", "float"), ("outWeight", "float") }) T(o, l + 4, w, q, 4);
          foreach (var q in new[] { "m_PreInfinity", "m_PostInfinity", "m_RotationOrder" }) T(o, l + 1, "int", q, 4); return; }
        if (nm == "UnityEngine.Gradient") { T(o, l, "Gradient", n, 168); for (int i = 0; i < 8; i++) { T(o, l + 1, "ColorRGBA", "key" + i, 16); foreach (var c in "rgba") T(o, l + 2, "float", c.ToString(), 4); }
          for (int i = 0; i < 16; i++) T(o, l + 1, "UInt16", (i < 8 ? "ctime" : "atime") + i % 8, 2);
          if (mj > 2022 || mj == 2022 && mn >= 2) { T(o, l + 1, "UInt8", "m_Mode", 1); T(o, l + 1, "SInt8", "m_ColorSpace", 1); } else T(o, l + 1, "int", "m_Mode", 4);
          T(o, l + 1, "UInt8", "m_NumColorKeys", 1); T(o, l + 1, "UInt8", "m_NumAlphaKeys", 1, RATA); return; }
        { var fs = Bawaan[nm]; T(o, l, t.Name, n, fs.Sum(x => x.Item3)); foreach (var (a, b, c) in fs) T(o, l + 1, b, a, c); return; }
      case "a": T(o, l, "vector", n, -1, 0x8000); T(o, l + 1, "Array", "Array", -1, RATA, 1); T(o, l + 2, "int", "size", 4); NodeTipe(o, l + 2, El(t), "data"); 
        { var d = o.Last(x => x.l == l + 2 && x.n == "data"); if (Jenis(El(t)) == "p") d.meta &= ~RATA; } return;
      case "o": T(o, l, t.Name, n, -1); foreach (var f in Field(t)) NodeTipe(o, l + 1, f.FieldType, f.Name, Ref(f)); return; } }
  static JsonElement? Ambil(JsonElement? v, string k) => v is { ValueKind: JsonValueKind.Object } x && x.TryGetProperty(k, out var r) ? r : null;
  class Reg { public List<JsonElement> isi = new(); public long Tambah(JsonElement? v) { if (v == null || v.Value.ValueKind == JsonValueKind.Null) return -2; isi.Add(v.Value); return 1000 + isi.Count; } }
  static void Nilai(Tulis w, Type t, JsonElement? v, Reg reg, bool sr = false, bool larik = false) {
    if (sr) { if (t.IsArray || Nm(t) == "System.Collections.Generic.List`1") { var ls = v?.EnumerateArray().ToList() ?? new(); w.I(ls.Count); foreach (var e in ls) w.B(BitConverter.GetBytes(reg.Tambah(e))); w.Rata(); } else w.B(BitConverter.GetBytes(reg.Tambah(v))); return; }
    var nm = Nm(t); switch (Jenis(t)) {
      case "s": w.S(v?.GetString()); return;
      case "p": { var (a, b) = Prim[t.IsEnum ? t.GetEnumUnderlyingType().FullName : nm]; double d = v is { } x ? x.ValueKind == JsonValueKind.True ? 1 : x.ValueKind == JsonValueKind.False ? 0 : x.GetDouble() : 0;
          if (a == "float") w.B(BitConverter.GetBytes((float)d)); else if (a == "double") w.B(BitConverter.GetBytes(d)); else w.B(BitConverter.GetBytes((long)d).Take(b).ToArray()); if (b < 4 && !larik) w.Rata(); return; }
      case "r": { long id = v is { ValueKind: JsonValueKind.Number } x ? x.GetInt64() : 0; w.I(0); w.B(BitConverter.GetBytes(id)); return; }
      case "b": { int n = nm is "UnityEngine.Bounds" or "UnityEngine.BoundsInt" ? 24 : nm == "UnityEngine.Gradient" ? (mj > 2022 || mj == 2022 && mn >= 2 ? 164 : 168) : nm == "UnityEngine.AnimationCurve" ? 0 : Bawaan[nm].Sum(x => x.Item3);
          if (nm == "UnityEngine.AnimationCurve") { w.I(2); for (int i = 0; i < 2; i++) { foreach (var q in new float[] { i, i, 1, 1 }) w.B(BitConverter.GetBytes(q)); w.I(0); w.B(BitConverter.GetBytes(0.3333333f)); w.B(BitConverter.GetBytes(0.3333333f)); } w.I(2); w.I(2); w.I(4); }
          else if (nm.Contains("Int") || nm.EndsWith("LayerMask") || nm.EndsWith("RectOffset")) for (int i = 0; i < n / 4; i++) w.I(i + 3); else if (nm == "UnityEngine.Gradient") { for (int i = 0; i < 32; i++) w.B(BitConverter.GetBytes(1f)); w.B(new byte[n - 128]); } else for (int i = 0; i < n / 4; i++) w.B(BitConverter.GetBytes(0.5f * i)); return; }
      case "a": { var ls = v is { ValueKind: JsonValueKind.Array } x ? x.EnumerateArray().ToList() : new(); w.I(ls.Count); foreach (var e in ls) Nilai(w, El(t), e, reg, false, true); w.Rata(); return; }
      case "o": foreach (var f in Field(t)) Nilai(w, f.FieldType, Ambil(v, f.Name), reg, Ref(f)); return; } }
  static bool AdaRef(Type t, int d = 0) => d < 8 && Field(t).Any(f => Ref(f) || (Jenis(f.FieldType) == "o" && AdaRef(f.FieldType, d + 1)) || (Jenis(f.FieldType) == "a" && Jenis(El(f.FieldType)) == "o" && AdaRef(El(f.FieldType), d + 1)));
  static void Main() {
    var js = JsonDocument.Parse(Console.OpenStandardInput()).RootElement; var man = js.GetProperty("managed").GetString();
    var dll = js.GetProperty("dll").EnumerateArray().Select(x => x.GetString()).ToList(); var u = js.GetProperty("unity"); mj = u[0].GetInt32(); mn = u[1].GetInt32();
    var peta = new Dictionary<string, string>(); foreach (var p in Directory.GetFiles(man, "*.dll").Concat(dll)) peta[Path.GetFileNameWithoutExtension(p)] = p;
    using var c = new MetadataLoadContext(new PathAssemblyResolver(peta.Values), "mscorlib");
    Type Cari(string k) { var x = k.Split('|'); return c.LoadFromAssemblyName(x[0]).GetType(x[1], true); }
    var tipe = new Dictionary<string, object>(); var rf = new Dictionary<string, object>(); var hasil = new List<object>();
    object Bentuk(List<Node> o) => o.Select((x, i) => new { m_Level = x.l, m_Type = x.t, m_Name = x.n, m_ByteSize = x.sz, m_Version = x.v, m_TypeFlags = x.f, m_Index = i, m_MetaFlag = x.meta, m_RefTypeHash = 0 }).ToList();
    foreach (var ob in js.GetProperty("objek").EnumerateArray()) {
      var k = ob.GetProperty("kelas").GetString(); var t = Cari(k); bool ada = AdaRef(t);
      if (!tipe.ContainsKey(k)) { var o = new List<Node>(); T(o, 0, "MonoBehaviour", "Base", -1, 0x8000); NodePPtr(o, 1, "GameObject", "m_GameObject"); T(o, 1, "UInt8", "m_Enabled", 1, RATA); NodePPtr(o, 1, "MonoScript", "m_Script"); NodeStr(o, 1, "m_Name");
        foreach (var f in Field(t)) NodeTipe(o, 1, f.FieldType, f.Name, Ref(f));
        if (ada) { T(o, 1, "ManagedReferencesRegistry", "references", -1, 0x8000); T(o, 2, "int", "version", 4); T(o, 2, "vector", "RefIds", -1); T(o, 3, "Array", "Array", -1, RATA, 1); T(o, 4, "int", "size", 4); T(o, 4, "ReferencedObject", "data", -1); T(o, 5, "SInt64", "rid", 8);
          T(o, 5, "ReferencedManagedType", "type", -1); NodeStr(o, 6, "class"); NodeStr(o, 6, "ns"); NodeStr(o, 6, "asm"); T(o, 5, "ReferencedObjectData", "data", 0); }
        tipe[k] = Bentuk(o); }
      var w = new Tulis(); w.I(0); w.B(BitConverter.GetBytes(ob.TryGetProperty("go", out var g) ? g.GetInt64() : 0L)); w.I(1); w.I(ob.GetProperty("skrip_file").GetInt32()); w.B(BitConverter.GetBytes(ob.GetProperty("skrip_id").GetInt64())); w.S(ob.GetProperty("nama").GetString());
      var reg = new Reg(); JsonElement? v = ob.GetProperty("nilai"); foreach (var f in Field(t)) Nilai(w, f.FieldType, Ambil(v, f.Name), reg, Ref(f));
      if (ada) { var isi = new Tulis(); int n = 0; for (int i = 0; i < reg.isi.Count; i++) { var e = reg.isi[i]; var kt = e.GetProperty("$tipe").GetString(); var tt = Cari(kt); isi.B(BitConverter.GetBytes(1001L + i)); isi.S(tt.Name); isi.S(tt.Namespace ?? ""); isi.S(kt.Split('|')[0]);
            foreach (var f in Field(tt)) Nilai(isi, f.FieldType, Ambil(e, f.Name), reg, Ref(f)); n++;
            if (!rf.ContainsKey(kt)) { var o = new List<Node>(); T(o, 0, tt.Name, "Base", -1); foreach (var f in Field(tt)) NodeTipe(o, 1, f.FieldType, f.Name, Ref(f)); rf[kt] = Bentuk(o); } }
        w.I(2); w.I(n); w.B(isi.m.ToArray()); w.Rata(); }
      hasil.Add(new { id = ob.GetProperty("id").GetInt64(), hex = Convert.ToHexString(w.m.ToArray()) }); }
    Console.OutputEncoding = new UTF8Encoding(false); Console.Out.Write(JsonSerializer.Serialize(new { tipe, @ref = rf, objek = hasil })); } }
