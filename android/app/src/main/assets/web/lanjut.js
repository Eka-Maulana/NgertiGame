/* NgertiGame: bagian tampilan yang jarang dipakai. BUKAN skrip biasa: isinya dievaluasi oleh lanjut() di index.html
   (eval langsung di dalam closure index.html), jadi semua variabel & fungsi index.html bisa dipakai di sini, dan
   fungsi di sini dipanggil index.html lewat rintisan bernama sama. Hanya deklarasi fungsi; baris terakhir mendaftarkannya. */
"use strict";
/** Opsi jenis teks yang diambil + aturan notetag/plugin (MV/MZ) / aturan Unity + AI pilah (Unity) + kamus jangan diterjemahkan (semua engine). */
function bukaOpsiEkstrak(s){
  let d;try{d=oct("ekstrak_opsi",[s.folder])}catch(e){pesan(e.message);return}
  const k=d.bisa?Object.keys(d.ket||{}):[], aturanAda=d.unity||s.engine==="MV"||s.engine==="MZ";
  const JK={kalimat:"kalimat",nama:"nama",ui:"label UI",teknis:"teknis"}, KP={ambil:"diambil",lewati:"dilewati",ragu:"ragu, dilewati",tetap:"ikut aturan"};
  const vonis=v=>v?(JK[v[0]]||v[0])+" "+v[1]+"%":"";
  let ai="";
  if(d.ai){
    const r=(d.ai&&d.ai.ringkas)||{}, g=(d.ai&&d.ai.kelompok)||[];
    ai='<h4 style="margin:14px 2px 6px">AI memilah teks</h4>'+
      '<label class="fol"><input type="checkbox" id="aiAktif"'+(d.ai_aktif?' checked':'')+' style="width:20px;height:20px"><span class="t"><b>AI menilai per jalur field mana kalimat dan mana kode</b><div class="mut kecil">Saat Ambil teks. Dua model berbeda harus sepakat sebelum field baru diambil atau field lama dibuang. Kalau ragu, field dilewati, jadi game tetap aman. Butuh key AI.</div></span></label>'+
      (g.length?'<div class="mut kecil" style="margin:6px 2px">Ambil teks terakhir: '+(r.ditambah||0)+' baris ditambah dari field baru, '+(r.dibuang||0)+' baris teknis dibuang, '+(r.ragu||0)+' kelompok ragu dilewati.</div>'+
        '<details style="margin:4px 2px"><summary class="mut kecil">Lihat '+d.ai.jumlah+' keputusan per field</summary>'+
        g.map(x=>'<div class="fol"><span class="t"><b>'+esc(x.kunci)+'</b> <span class="chip'+(x.keputusan==="ambil"?' ok':'')+'">'+esc(KP[x.keputusan]||x.keputusan||"")+'</span><div class="mut kecil">'+(x.n||0)+' string · '+esc([vonis(x.j1),vonis(x.j2)].filter(Boolean).join(" / "))+(x.contoh&&x.contoh.length?' · mis. '+esc(x.contoh.slice(0,2).map(c=>'"'+String(c).slice(0,50)+'"').join(", ")):'')+'</div></span></div>').join("")+
        '<button class="btn lebar" id="aiUlang" style="margin-top:8px">Nilai ulang saat Ambil teks berikutnya</button></details>':
        '<div class="mut kecil" style="margin:6px 2px">Belum ada keputusan. Jalankan <b>1 Ambil teks</b>.</div>');
  }
  lembar("Opsi & aturan ambil teks",
    (d.unity?'<div class="pesan">Aturan Unity untuk game ini (<code>aturan_unity.txt</code>). Baris yang ditolak aturan tidak diambil, dan saat Inject teks aslinya dipakai.</div>':
    (aturanAda?'<div class="pesan">Teks berisiko (komentar, script, plugin) tetap masuk <b>Tinjau teks berisiko</b> dan baru diterjemahkan bila kamu setujui. Hilangkan centang untuk tidak mengambilnya sama sekali.</div>':''))+
    k.map(x=>'<label class="fol"><input type="checkbox" data-o="'+x+'"'+(d.opsi[x]?' checked':'')+' style="width:20px;height:20px"><span class="t"><b>'+esc(d.ket[x])+'</b>'+(x==="notetag_umum"?'<div class="mut kecil">Mati = aman (bawaan). Nyalakan bila deskripsi/teks game ada di notetag.</div>':'')+'</span></label>').join("")+
    (!aturanAda?'':(d.unity?'<div class="mut kecil" style="margin:0 2px 6px">Satu per baris, berlaku saat Ambil teks dan Inject. <code>ignore_asset: *_config*</code> = lewati aset · <code>allow_asset:</code> = izinkan walau cocok · <code>ignore_field: speakerId</code> = jangan ambil field itu · <code>allow_field: description</code> = paksa ambil · <code>ignore_text: ^[A-Z_]+$</code> = abaikan baris (regex).</div>':
    '<h4 style="margin:14px 2px 6px">Aturan tambahan</h4><div class="mut kecil" style="margin:0 2px 6px">Satu per baris. <code>note: Help Description</code> = ambil isi notetag itu · <code>plugin: NamaPlugin.parameter</code> = parameter plugin langsung diterjemahkan (<code>.*</code> = semua).</div>')+
    '<textarea id="aeTeks" rows="8" style="width:100%;font-family:monospace;font-size:13px">'+esc(d.aturan)+'</textarea>')+
    ai+
    '<h4 style="margin:14px 2px 6px">Kamus jangan diterjemahkan</h4><div class="mut kecil" style="margin:0 2px 6px">Dicek paling awal saat Ambil teks, jadi isinya tidak pernah dikirim ke penerjemah. Satu per baris: teks persis · <code>/regex/</code> · <code>field: Kelas:jalur</code> (Unity). Field yang dinilai AI sebagai kode masuk ke blok otomatis. Hapus barisnya bila ternyata teks yang tampil, dan AI tidak menulisnya lagi.</div>'+
    '<textarea id="jtTeks" rows="7" style="width:100%;font-family:monospace;font-size:13px">'+esc(d.jt||"")+'</textarea>'+
    '<details style="margin:8px 2px"><summary class="mut kecil">Kamus bersama (berlaku untuk semua game)</summary><textarea id="jtBersama" rows="6" style="width:100%;font-family:monospace;font-size:13px;margin-top:6px">'+esc(d.jt_bersama||"")+'</textarea></details>'+
    '<button class="btn p lebar" id="aeSimpan" style="margin-top:10px">Simpan</button><div class="mut kecil" style="margin:8px 2px">Jalankan <b>1 Ambil teks</b> lagi agar berlaku. Terjemahan yang sudah ada tidak hilang.</div>',
    el=>{
      if($("aiUlang"))$("aiUlang").onclick=()=>{try{oct("ai_pilah_lupakan",[s.folder]);pesan("Keputusan AI dihapus. Jalankan Ambil teks agar dinilai ulang.")}catch(e){pesan(e.message)}};
      $("aeSimpan").onclick=()=>{
      const o={};el.querySelectorAll("[data-o]").forEach(c=>o[c.getAttribute("data-o")]=c.checked);
      try{const r=oct("ekstrak_opsi_simpan",[s.folder,k.length?o:null,aturanAda?$("aeTeks").value:null,$("jtTeks").value,$("jtBersama").value,$("aiAktif")?$("aiAktif").checked:null]);
        pesan("Tersimpan"+(r.aturan?" · "+r.aturan+" aturan":"")+(r.jt?" · kamus "+r.jt+" isi":"")+". Jalankan Ambil teks lagi.")}catch(e){pesan(e.message)}
    }});
}
/** Laporan uji main muncul hanya bila ada yang baru untuk ditindaklanjuti. Baris kepanjangan, baris yang menunggu
 *  persetujuan dan huruf yang sudah pernah dilaporkan tidak memunculkannya lagi; laporan terakhir tetap bisa dibuka
 *  dari "Laporan uji main terakhir". */
function laporanUji(r,f,paksa){
  const kunci="ujiLapor:"+f;let lama={};
  try{lama=JSON.parse(localStorage.getItem(kunci)||"{}")||{}}catch(e){lama={}}
  const kp=x=>"p|"+x.rel+"|"+x.id,kt=x=>"t|"+x.rel+"|"+x.id,kf=x=>"f|"+x.huruf;
  const baruP=(r.panjang||[]).filter(x=>!lama[kp(x)]),baruT=(r.tinjau||[]).filter(x=>!lama[kt(x)]),baruF=r.font&&!lama[kf(r.font)];
  const penting=r.ubah||(r.galat&&r.galat.length)||r.lolos_baru||baruP.length||baruT.length||baruF||(r.variabel&&r.variabel.length);
  if(!paksa){
    (r.panjang||[]).forEach(x=>lama[kp(x)]=1);(r.tinjau||[]).forEach(x=>lama[kt(x)]=1);if(r.font) lama[kf(r.font)]=1;
    const ks=Object.keys(lama);if(ks.length>3000) ks.slice(0,ks.length-3000).forEach(k=>delete lama[k]);
    try{localStorage.setItem(kunci,JSON.stringify(lama))}catch(e){}
    if(r.dilihat||penting) try{localStorage.setItem("ujiLapTerakhir:"+f,JSON.stringify(r))}catch(e){}
    if(!penting){if(r.dilihat) pesan("Uji main selesai: "+r.dilihat+" baris tampil, tidak ada masalah baru.");return}
  }
  const ada=r.ubah||r.dilihat||(r.lolos&&r.lolos.length)||(r.panjang&&r.panjang.length)||r.font||(r.galat&&r.galat.length)||(r.tinjau&&r.tinjau.length)||(r.variabel&&r.variabel.length);
  if(!ada){if(paksa) pesan("Belum ada laporan uji main.");return}
  const pr=r.total?Math.round(100*(r.cakupan||0)/r.total):0;
  let h='<div class="pesan ok">👁 <b>'+r.dilihat+'</b> baris tampil di sesi ini'+(r.dilihat_baru?' (<b>'+r.dilihat_baru+'</b> baru pertama kali)':'')+'.'+(r.total?' Total yang pernah dicek di game: <b>'+(r.cakupan||0)+'</b> dari '+r.total+' baris ('+pr+'%).':'')+'</div>';
  if(r.ubah) h+='<div class="pesan">✏️ <b>'+r.ubah+'</b> teks yang kamu ubah saat main sudah masuk ke editor. Masukkan ke game lagi agar tampil di game.</div>';
  if(r.galat&&r.galat.length) h+='<h4 style="margin:12px 2px 6px">⚠ Error di game</h4>'+r.galat.map(g=>'<div class="pesan wr" style="font-family:monospace;font-size:12.5px;white-space:pre-wrap;word-break:break-word">'+esc(g.slice(0,400))+'</div>').join("");
  if(r.lolos&&r.lolos.length){
    h+='<h4 style="margin:12px 2px 6px">🕳 Teks lolos: '+r.lolos.length+(r.lolos_baru?' ('+r.lolos_baru+' baru)':'')+'</h4><div class="mut kecil" style="margin:0 2px 6px">Tampil di game tetapi tidak ikut terambil (dibuat plugin/kode game). Sudah dimasukkan ke bagian <b>Teks lolos</b>: terjemahkan (langkah 2 atau di editor), lalu Masukkan ke game.</div>'+
      r.lolos.slice(0,6).map(x=>'<div class="pesan" style="white-space:pre-wrap">'+esc(x.t.slice(0,160))+'<div class="mut kecil">'+esc(x.lok||"")+(x.sumber?' · ada di '+esc(x.sumber):'')+'</div></div>').join("")+
      '<button class="btn lebar" id="luLolos">📝 Buka teks lolos di editor</button>';
  }
  if(r.variabel&&r.variabel.length){const v=r.variabel.slice(-15).reverse();
    h+='<h4 style="margin:12px 2px 6px">🔀 Perubahan switch/variabel yang dipantau: '+r.variabel.length+'</h4>'+
      v.map(x=>'<div class="pesan" style="font-size:13px"><b>'+esc(x.k)+'</b> '+esc(x.n||"")+': '+esc(x.a)+' → <b>'+esc(x.b)+'</b>'+(x.s?'<div class="mut kecil">'+esc(x.s)+'</div>':'')+'</div>').join("")}
  if(r.panjang&&r.panjang.length){
    h+='<h4 style="margin:12px 2px 6px">📏 Kepanjangan di layar: '+r.panjang.length+' baris</h4><div class="mut kecil" style="margin:0 2px 6px">Teks lebih lebar dari jendelanya (terpotong / dipadatkan). Sudah ditandai ❓ cek di editor. Ketuk untuk membetulkan.</div>'+
      r.panjang.slice(0,8).map((x,i)=>'<button class="fol" data-lp="'+i+'" style="width:100%;text-align:left"><span class="t">'+esc(String(x.teks||"").slice(0,120))+'<div class="mut kecil">+'+x.lebih+'px · '+esc(x.jendela||"")+'</div></span></button>').join("");
  }
  if(r.tinjau&&r.tinjau.length) h+='<h4 style="margin:12px 2px 6px">🛡 Tampil di game, masih menunggu persetujuan: '+r.tinjau.length+'</h4><div class="mut kecil" style="margin:0 2px 6px">Baris ini ada di <b>Tinjau teks berisiko</b> dan belum disetujui, jadi masih bahasa asli di game. Ketuk untuk memeriksa lalu setujui.</div>'+
    r.tinjau.slice(0,6).map((x,i)=>'<button class="fol" data-lt="'+i+'" style="width:100%;text-align:left"><span class="t">'+esc(x.teks.slice(0,120))+'</span></button>').join("");
  if(r.font) h+='<h4 style="margin:12px 2px 6px">🔤 Huruf tidak ada di font game</h4><div class="pesan am">Huruf <b style="font-size:18px">'+esc(r.font.huruf)+'</b> tampil sebagai kotak kosong di game'+(r.font.font?' (font '+esc(r.font.font)+')':'')+'.</div>'+
    (r.font.bisa_ganti?'<button class="btn p lebar" id="luHuruf">Ganti '+esc(r.font.bisa_ganti)+' dengan huruf aman di semua terjemahan</button>':'');
  lembar("Laporan uji main",h,el=>{
    const st=()=>{if(S.game!==f) S.game=f;return muatStatus()};
    const bl=el.querySelector("#luLolos");if(bl) bl.onclick=()=>{try{keEditor(st(),"teks_lolos.json","")}catch(e){pesan(e.message)}};
    el.querySelectorAll("[data-lt]").forEach(b=>b.onclick=()=>{const x=r.tinjau[+b.getAttribute("data-lt")];try{keEditor(st(),x.rel,x.id)}catch(e){pesan(e.message)}});
    el.querySelectorAll("[data-lp]").forEach(b=>b.onclick=()=>{const x=r.panjang[+b.getAttribute("data-lp")];try{keEditor(st(),x.rel,x.id)}catch(e){pesan(e.message)}});
    const bh=el.querySelector("#luHuruf");if(bh) bh.onclick=()=>{try{const g=oct("ganti_huruf",[f,r.font.bisa_ganti]);pesan("✓ "+g.jumlah+" baris diganti. Masukkan ke game lagi.");bh.disabled=true}catch(e){pesan(e.message)}};
  });
}
/** Kunci beberapa istilah / nama tokoh sekaligus: pilih jenisnya, lalu disimpan ke Istilah wajib. xs: [{asli, tl}] */
function lembarKunci(folder,xs,selesai){
  const n=xs.length,adaTl=xs.filter(x=>x.tl&&!String(x.tl).startsWith("=")).length;let jenis="label";
  const kartu=(v,j,k,c)=>'<button class="pilihK'+(v===jenis?' on':'')+'" data-v="'+v+'"><span class="bulat"></span><span class="t"><b>'+j+'</b><span>'+k+'</span><span class="kecil mut">'+c+'</span></span></button>';
  lembar("Kunci "+n+" pilihan",
    '<div id="kkJenis">'+kartu("label","Kunci label","Wajib di menu, perintah, dan nama item. Di dialog boleh disesuaikan konteks.","Cocok untuk menu, skill, item.")+
      kartu("penuh","Kunci utuh","Selalu ditulis sama di mana pun, termasuk di dialog.","Cocok untuk nama tokoh dan tempat.")+'</div>'+
    (adaTl?'<label class="cek"><input type="checkbox" id="kkAsli"><span>Tulis persis seperti teks aslinya (tidak diterjemahkan)<div class="mut kecil">Tanpa centang, '+adaTl+' yang sudah punya terjemahan dikunci pada terjemahannya.</div></span></label>':'')+
    '<div class="baris" style="margin-top:12px"><button class="btn p" id="kkOk">'+ik("gembok",18)+'Kunci '+n+'</button><button class="btn" id="kkLepas">Lepas kunci</button></div>',
    el=>{
      el.querySelectorAll("[data-v]").forEach(b=>b.onclick=()=>{jenis=b.getAttribute("data-v");el.querySelectorAll("[data-v]").forEach(q=>q.classList.toggle("on",q===b))});
      const jalan=(j,asli)=>{let r;try{r=oct("istilah_kunci",[folder,xs,j,asli])}catch(e){kabar(e.message);return}
        tutupLembar();selesai&&selesai(r);
        if(r.kosong.length) kabar(r.dikunci+" sudah dikunci. "+r.kosong.length+" dilewati karena terjemahannya belum diisi: "+r.kosong.slice(0,8).join(", ")+(r.kosong.length>8?"…":"")+". Isi dulu terjemahannya, atau centang Tulis persis seperti teks aslinya.");
        else pesan(j?r.dikunci+" dikunci ("+(j==="label"?"kunci label":"kunci utuh")+")"+(r.baru?", "+r.baru+" ditambahkan ke istilah":""):"Kunci "+r.dikunci+" istilah dilepas")};
      $("kkOk").onclick=()=>jalan(jenis,!!($("kkAsli")&&$("kkAsli").checked));$("kkLepas").onclick=()=>jalan("",false);
    });
}
// ---------------- profil tokoh (blok TOKOH di ringkasan.txt, dibaca AI) ----------------
const tungguProfil={},hasilProfil={};          // folder -> jawaban AI yang belum diperiksa (lembarnya sempat ditutup)
function profilTokoh(folder){
  octLatar("tokoh_data",[folder]).then(d=>{
    let T=d.tokoh.slice(),mode=false,semuaTampil=false,isiJalan=0;const pil=new Set(),pilAI=new Set();
    // yang bisa diisi AI: pembicara tanpa profil, dan tokoh berprofil yang belum punya gaya bicara
    const perluIsi=()=>d.pembicara.filter(p=>{const t=T.find(t=>t.asli===p.nama);return !t||!t.gaya});
    const tampilIsi=()=>{const b=perluIsi();return semuaTampil?b:b.slice(0,30)};
    const isiH=()=>{
      const b=perluIsi();if(!b.length) return "";const x=tampilIsi(),bisa=x.filter(p=>!p.umum),semua=bisa.length&&bisa.every(p=>pilAI.has(p.nama));
      return '<div class="judulb"><span>Belum punya gaya bicara ('+b.length+')</span></div>'+
        '<div class="mut kecil" style="margin:0 2px 8px">Centang beberapa tokoh, lalu AI menebak nama, gender, dan gaya bicaranya dari dialog mereka. Hasilnya kamu periksa dulu sebelum disimpan.</div>'+
        '<div class="istBar"><span class="jml">'+pilAI.size+' dipilih</span><button class="btn tks" id="pfSemua">'+(semua?'Batal pilih semua':'Pilih semua ('+bisa.length+')')+'</button><div class="aks"><button class="btn p" id="pfIsi"'+(pilAI.size&&!tungguProfil[folder]?'':' disabled')+'>'+ik("kilat",18)+(tungguProfil[folder]?'AI sedang membaca dialog…':'Isi profil dengan AI')+(pilAI.size?' ('+pilAI.size+')':'')+'</button></div></div>'+
        '<div class="kartu">'+x.map(p=>{const ada=T.some(t=>t.asli===p.nama);
          return '<div class="fol brsIsi"><label class="t"><input type="checkbox" class="pil" data-ai="'+esc(p.nama)+'"'+(pilAI.has(p.nama)?' checked':'')+'><span class="t">'+esc(p.nama)+'<span class="mut kecil"> · '+p.n+' baris'+(ada?' · sudah ada, gaya bicara kosong':'')+'</span>'+
            (p.umum?'<div class="mut kecil">Bukan satu tokoh, sebaiknya dilewati</div>':'')+'</span></label><button class="btn" data-tp="'+esc(p.nama)+'">Isi sendiri</button></div>'}).join("")+'</div>'+
        (b.length>x.length?'<button class="btn lebar" id="pfLagi">Tampilkan semua ('+b.length+')</button>':'');
    };
    const daftarH=()=>{
      return '<div class="mut kecil" style="margin:0 2px 8px">AI membaca profil ini saat menerjemahkan dialog tokoh tersebut: nama terkunci, kata ganti (aku-kamu / gue-lo / saya-Anda), dan nada bicara ikut diatur.</div>'+
        (T.length?mode?'<div class="istBar"><span class="jml">'+pil.size+' dipilih</span><button class="btn tks" id="tSemua">'+(T.every(t=>pil.has(t.asli))?'Batal pilih semua':'Pilih semua ('+T.length+')')+'</button><button class="btn tks" id="tSelesai">Selesai</button><div class="aks"><button class="btn p" id="tKunci"'+(pil.size?'':' disabled')+'>'+ik("gembok",18)+'Kunci…</button></div></div>'
          :'<div class="baris" style="margin-bottom:8px"><button class="btn" id="tPilih">Pilih beberapa untuk dikunci</button></div>':'')+
        '<div class="kartu">'+(T.length?T.map((t,i)=>'<button class="fol" data-ti="'+i+'" style="width:100%;text-align:left">'+(mode?'<input type="checkbox" class="pil"'+(pil.has(t.asli)?' checked':'')+' tabindex="-1">':'')+'<span class="t"><b>'+esc(t.asli)+'</b> → '+esc(t.tetap?t.asli:(t.latin||"?"))+
          '<div class="mut kecil">'+esc([t.gender,t.gaya].filter(Boolean).join(" · ")||"belum ada gaya bicara")+(t.contoh?' · “'+esc(t.contoh.slice(0,40))+'”':'')+'</div>'+
          (t.pelajaran&&t.pelajaran.length?'<div class="mut kecil">Dari koreksimu: '+esc(t.pelajaran.slice(0,3).join("; "))+'</div>':'')+'</span></button>').join("")
          :'<div class="mut">Belum ada tokoh. Pilih dari daftar di bawah.</div>')+'</div>'+
        (hasilProfil[folder]?'<button class="btn p lebar" id="pfHasil">Cek '+hasilProfil[folder].hasil.length+' profil dari AI</button>':'')+
        (mode?'':isiH())+
        '<button class="btn lebar" id="tTambah">+ Tambah tokoh</button>';
    };
    const simpan=psn=>{try{oct("tokoh_simpan",[folder,T]);pesan(psn);if(S.ruang==="istilah") try{rRuang()}catch(e){}}catch(e){kabar(e.message);return false}return true};
    const ubah=(i,asliBaru)=>{
      const t=i==null?{asli:asliBaru||"",latin:"",tetap:false,gender:"",gaya:"",contoh:""}:T[i];
      lembar(i==null?"Tambah tokoh":"Profil "+t.asli,
        '<label class="mut kecil">Nama asli di naskah (persis)</label><input class="isian" id="tAsli" value="'+esc(t.asli)+'" autocomplete="off">'+
        '<label class="mut kecil">Ditulis sebagai</label><input class="isian" id="tLatin" value="'+esc(t.latin)+'" placeholder="mis. Alice" autocomplete="off"'+(t.tetap?' disabled':'')+'>'+
        '<label class="cek"><input type="checkbox" id="tTetap"'+(t.tetap?' checked':'')+'><span>Nama tetap persis seperti aslinya</span></label>'+
        '<label class="mut kecil">Gender</label><select class="isian" id="tGender">'+[["","belum tahu"],["perempuan","perempuan"],["laki-laki","laki-laki"]].map(g=>'<option value="'+g[0]+'"'+(t.gender===g[0]?' selected':'')+'>'+g[1]+'</option>').join("")+'</select>'+
        '<label class="mut kecil">Gaya bicara & panggilan</label><input class="isian" id="tGaya" value="'+esc(t.gaya)+'" placeholder="mis. aku-kamu, ceria, memanggil Bob &quot;Kak&quot;" autocomplete="off">'+
        '<div class="baris" style="flex-wrap:wrap;gap:6px;margin:-2px 0 8px">'+["aku-kamu","gue-lo","saya-Anda","sopan","kasar","ceria","dingin","manja","kuno/bangsawan"].map(x=>'<button class="chip" data-g="'+x+'">'+x+'</button>').join("")+'</div>'+
        '<label class="mut kecil">Contoh ucapan dalam terjemahan (opsional, jadi patokan nada)</label><input class="isian" id="tContoh" value="'+esc(t.contoh)+'" placeholder="mis. Hehe, ayo cepat!" autocomplete="off">'+
        ((t.pelajaran&&t.pelajaran.length)||(t.pelajaran_contoh&&t.pelajaran_contoh.length)?'<div class="pesan ok kecil"><b>Dari koreksimu</b>'+(t.pelajaran_dari?' (sebagian dibawa dari '+esc(t.pelajaran_dari)+')':'')+': '+
          esc((t.pelajaran||[]).join("; ")||"-")+((t.pelajaran_contoh||[]).length?'<br>Contoh yang sudah kamu periksa: '+esc(t.pelajaran_contoh.join(" / ")):'')+
          '<div class="mut kecil" style="margin-top:4px">Disusun otomatis dari suntinganmu di editor dan ikut dikirim ke AI. Untuk mengubahnya, sunting terjemahan tokoh ini.</div></div>':'')+
        '<div class="baris"><button class="btn p" id="tSimpan">Simpan</button>'+(i==null?'':'<button class="btn bahaya" id="tHapus">Hapus</button>')+'</div>',
        el=>{
          $("tTetap").onchange=function(){$("tLatin").disabled=this.checked};
          el.querySelectorAll("[data-g]").forEach(b=>b.onclick=()=>{const v=$("tGaya").value.trim(),x=b.getAttribute("data-g");if(!v.split(/,\s*/).includes(x)) $("tGaya").value=v?v+", "+x:x});
          $("tSimpan").onclick=()=>{
            const a=$("tAsli").value.trim();if(!a){pesan("Nama asli belum diisi");return}
            if(T.some((y,j)=>j!==i&&y.asli===a)){pesan("'"+a+"' sudah ada");return}
            const baru={asli:a,latin:$("tLatin").value.trim(),tetap:$("tTetap").checked,gender:$("tGender").value,gaya:$("tGaya").value.trim(),contoh:$("tContoh").value.trim(),
              pelajaran:t.pelajaran,pelajaran_contoh:t.pelajaran_contoh,pelajaran_dari:t.pelajaran_dari};
            const lama=T.slice();if(i==null) T.push(baru); else T[i]=baru;
            if(simpan("Profil disimpan")) buka(); else T=lama;
          };
          if($("tHapus")) $("tHapus").onclick=async()=>{if(!await tanya("Hapus profil '"+t.asli+"'?",{ok:"Hapus",bahaya:true})) return;const lama=T.slice();T.splice(i,1);if(simpan("Profil dihapus")) buka(); else T=lama};
        });
    };
    /** Jawaban AI diperiksa dulu: yang dicentang disimpan, isian yang sudah ada tidak pernah ditimpa. */
    const periksa=()=>{const r=hasilProfil[folder];if(!r) return buka();
      const asing=p=>!p.latin&&!p.tetap&&/[^\u0000-\u024f]/.test(p.asli);
      const pakai=new Set(r.hasil.filter(p=>!p.umum&&!asing(p)).map(p=>p.asli));
      const gbr=()=>lembar("Cek profil dari AI",
        '<div class="mut kecil" style="margin:0 2px 8px">Ini tebakan AI dari dialog. Hilangkan centang yang keliru. Setelah disimpan, tiap profil tetap bisa diubah.</div>'+
        '<div class="istBar"><span class="jml">'+pakai.size+' dari '+r.hasil.length+' dipakai</span><div class="aks"><button class="btn p" id="pfSimpan"'+(pakai.size?'':' disabled')+'>Simpan '+pakai.size+' profil</button><button class="btn" id="pfBuang">Buang hasil</button></div></div>'+
        '<div class="kartu">'+r.hasil.map(p=>{const t=T.find(t=>t.asli===p.asli),nm=t?(t.tetap?t.asli:t.latin||"?"):(p.tetap?p.asli:p.latin||"?");
          return '<label class="fol"><input type="checkbox" class="pil" data-hp="'+esc(p.asli)+'"'+(pakai.has(p.asli)?' checked':'')+'><span class="t"><b>'+esc(p.asli)+'</b> → '+esc(nm)+'<div class="mut kecil">'+esc([(t&&t.gender)||p.gender||"gender belum tahu",p.gaya||"gaya bicara tidak tertebak"].join(" · "))+'</div>'+
            (p.umum?'<div class="mut kecil">Bukan satu tokoh</div>':asing(p)?'<div class="mut kecil">Penulisan namanya belum ada, isi sendiri</div>':'')+'</span></label>'}).join("")+'</div>'+
        (r.gagal.length?'<div class="pesan am">'+r.gagal.length+' belum terisi'+(r.sebab?' ('+esc(r.sebab)+')':'')+': '+esc(r.gagal.slice(0,10).join(", "))+(r.gagal.length>10?"…":"")+'. Pilih lagi nanti untuk mencobanya.</div>':''),el=>{
          el.querySelectorAll("[data-hp]").forEach(c=>c.onchange=()=>{const a=c.getAttribute("data-hp");if(c.checked) pakai.add(a);else pakai.delete(a);const y=$("lIsi").scrollTop;gbr();$("lIsi").scrollTop=y});
          $("pfBuang").onclick=()=>{delete hasilProfil[folder];buka()};
          $("pfSimpan").onclick=()=>{const lama=T;T=T.slice();
            r.hasil.filter(p=>pakai.has(p.asli)).forEach(p=>{const i=T.findIndex(t=>t.asli===p.asli);
              if(i<0) T.push({asli:p.asli,latin:p.latin,tetap:p.tetap,gender:p.gender,gaya:p.gaya,contoh:""});
              else T[i]=Object.assign({},T[i],{gender:T[i].gender||p.gender,gaya:T[i].gaya||p.gaya})});
            if(simpan(pakai.size+" profil disimpan. Dipakai mulai terjemahan berikutnya.")){delete hasilProfil[folder];pilAI.clear();buka()}else T=lama};
        });
      gbr()};
    const isiAI=()=>{const nama=[...pilAI],no=++isiJalan,tampak=id=>$(id)&&$("lembar").classList.contains("on");tungguProfil[folder]=true;
      lembar("Mengisi "+nama.length+" profil",'<div class="pesan" id="pfTunggu">AI membaca dialog '+nama.length+' tokoh…</div><div class="mut kecil" style="margin:10px 2px">Boleh ditutup. Hasilnya menunggu di Profil tokoh.</div><button class="btn lebar" id="pfKembali">Kembali ke daftar</button>',()=>{$("pfKembali").onclick=()=>buka()});
      octLatar("tokoh_isi_ai",[folder,nama],dt=>{const w=$("pfTunggu");if(w&&no===isiJalan) w.textContent="AI membaca dialog "+nama.length+" tokoh… "+dt+" detik"}).then(r=>{
        delete tungguProfil[folder];hasilProfil[folder]=r;if(tampak("pfTunggu")) periksa();else{if(tampak("pfSemua")) buka();pesan("Profil dari AI siap dicek di Profil tokoh")}})
        .catch(e=>{delete tungguProfil[folder];if(tampak("pfTunggu")||tampak("pfSemua")) buka();kabar(e.message)})};
    const buka=()=>lembar("Profil tokoh ("+T.length+")",daftarH(),el=>{
      const ulang=()=>{const y=$("lIsi").scrollTop;buka();$("lIsi").scrollTop=y};
      el.querySelectorAll("[data-ai]").forEach(c=>c.onchange=()=>{const a=c.getAttribute("data-ai");if(c.checked) pilAI.add(a);else pilAI.delete(a);ulang()});
      if($("pfSemua")) $("pfSemua").onclick=()=>{const b=tampilIsi().filter(p=>!p.umum),s=b.every(p=>pilAI.has(p.nama));b.forEach(p=>s?pilAI.delete(p.nama):pilAI.add(p.nama));ulang()};
      if($("pfLagi")) $("pfLagi").onclick=()=>{semuaTampil=true;ulang()};
      if($("pfIsi")) $("pfIsi").onclick=isiAI;
      if($("pfHasil")) $("pfHasil").onclick=periksa;
      el.querySelectorAll("[data-ti]").forEach(b=>b.onclick=()=>{const i=+b.getAttribute("data-ti");if(!mode){ubah(i);return}
        const a=T[i].asli;if(pil.has(a)) pil.delete(a);else pil.add(a);const y=$("lIsi").scrollTop;buka();$("lIsi").scrollTop=y});
      const pg=(id,f)=>{if($(id)) $(id).onclick=f};
      pg("tPilih",()=>{mode=true;pil.clear();buka()});pg("tSelesai",()=>{mode=false;buka()});
      pg("tSemua",()=>{const s=T.every(t=>pil.has(t.asli));T.forEach(t=>s?pil.delete(t.asli):pil.add(t.asli));buka()});
      pg("tKunci",()=>lembarKunci(folder,T.filter(t=>pil.has(t.asli)).map(t=>({asli:t.asli,tl:t.tetap?"=":t.latin||""})),()=>{if(S.ruang==="istilah") try{rRuang()}catch(e){}}));
      el.querySelectorAll("[data-tp]").forEach(b=>b.onclick=()=>{const n=b.getAttribute("data-tp"),i=T.findIndex(t=>t.asli===n);if(i<0) ubah(null,n);else ubah(i)});
      $("tTambah").onclick=()=>ubah(null);
    });
    buka();
  }).catch(e=>pesan(e.message));
}
function rIstilah(s){
  let d;try{d=oct("istilah_data",[s.folder])}catch(e){pesan(e.message);mundur();return true}
  const it=d.item,kosong=it.filter(x=>!x.tl).length,cari=(S.cariIst||"").toLowerCase();
  let h='<div class="mut kecil" style="margin:0 2px 12px">Nama dan istilah yang harus selalu diterjemahkan sama, misalnya <b>勇者 → Pahlawan</b>. Dipakai AI saat menerjemahkan dan diperiksa di Cek mutu.</div>';
  if(!d.diekstrak) h+='<div class="pesan am">Teks game belum diambil. Usulan otomatis baru bisa dibuat setelah <b>Ambil teks</b>; menambah sendiri tetap bisa.</div>';
  h+='<div class="baris" style="margin-bottom:12px"><button class="btn p" id="iTambah">'+ik("add",18)+'Tambah istilah</button>'+
    (d.diekstrak?'<button class="btn" id="iUsul">'+ik("cari",18)+'Cari usulan</button>':'')+'</div>';
  if(d.diekstrak) h+='<button class="btn lebar" id="iUsulAI" style="margin-bottom:12px">'+ik("kilat",18)+'Cari usulan dan isi dengan AI</button>';
  const lain=d.lain||[],mirip=lain.filter(x=>x.mirip);
  const isiSeri=x=>[x.jumlah?x.jumlah+' istilah':'',x.tokoh?x.tokoh+' profil tokoh'+(x.sama?' ('+x.sama+' muncul di sini)':''):''].filter(Boolean).join(" dan ");
  if(mirip.length&&(it.filter(x=>x.tl).length<5||d.tokoh<2)) h+='<div class="pesan ok"><b>Satu seri?</b>'+tny("seri")+' Game <b>'+esc(mirip[0].nama)+'</b> sudah punya '+isiSeri(mirip[0])+'. Pakai juga di sini agar nama, istilah, dan gaya bicara tokoh sama antar game.<br><button class="btn" data-ambil="'+esc(mirip[0].nama)+'" style="margin-top:8px">Ambil dari game itu</button></div>';
  h+='<div class="judulb"><span>Daftar istilah ('+it.length+')</span></div>';
  if(kosong) h+='<div class="pesan am">'+kosong+' istilah belum diisi, jadi belum dipakai.</div>';
  if(it.length>8) h+='<div class="field"><input id="iCari" placeholder="Cari istilah…" value="'+esc(S.cariIst||"")+'"></div>';
  const tampil=it.map((x,i)=>[x,i]).filter(([x])=>!cari||(x.asli+" "+x.tl).toLowerCase().includes(cari));
  // pilih banyak: Pilih semua (yang tampil, mengikuti pencarian) lalu Samakan dengan asli / Hapus sekaligus
  const pil=S.istPilih instanceof Set?S.istPilih:(S.istPilih=new Set()),mode=!!S.istMode&&it.length>0;
  for(const k of [...pil]) if(!it.some(x=>x.asli===k)) pil.delete(k);
  if(it.length) h+=mode?'<div class="istBar"><span class="jml" id="iJml">'+pil.size+' dipilih</span><button class="btn tks" id="iSemua">'+(tampil.length&&tampil.every(([x])=>pil.has(x.asli))?'Batal pilih semua':'Pilih semua ('+tampil.length+')')+'</button>'+
      '<button class="btn tks" id="iSelesai">Selesai</button><div class="aks">'+
      '<button class="btn p" id="iKunciB"'+(pil.size?'':' disabled')+'>'+ik("gembok",18)+'Kunci…</button>'+
      '<button class="btn bahaya" id="iHapusB"'+(pil.size?'':' disabled')+'>'+ik("hapus",18)+'Hapus</button></div></div>'
    :'<div class="baris" style="margin-bottom:8px"><button class="btn" id="iPilih">Pilih beberapa untuk dikunci atau dihapus</button></div>';
  h+='<div class="kartu" id="iDaf">'+(tampil.length?tampil.map(([x,i])=>'<div class="ist" data-i="'+i+'">'+(mode?'<input type="checkbox" class="pil"'+(pil.has(x.asli)?' checked':'')+' tabindex="-1">':'')+'<div class="t"><div class="a">'+esc(x.asli)+(x.auto?' <span class="chip">tokoh</span>':'')+'</div>'+
    (x.kunci?'<div class="b tetap">'+(x.kunci==="penuh"?'tetap seperti aslinya · kunci utuh':'tetap di menu/sistem · kunci label'+(x.padanan&&x.padanan.length?' (di kalimat: '+esc(x.padanan.join(" / "))+')':''))+'</div>':x.tl?'<div class="b">→ '+esc(x.tl)+(x.kunci_tl?' <span class="chip">'+(x.kunci_tl==="label"?"kunci label":"kunci utuh")+'</span>':'')+'</div>':'<div class="b blm">belum diisi, ketuk untuk mengisi</div>')+'</div>'+(mode?'':ik("edit",18))+'</div>').join("")
    :'<div class="mut">'+(it.length?'Tidak ada yang cocok.':'Belum ada istilah. Tekan <b>Cari usulan</b> atau <b>Tambah istilah</b>.')+'</div>')+'</div>';
  if(lain.length) h+='<div class="judulb"><span>Ambil dari game lain'+tny("seri")+'</span></div><div class="kartu">'+lain.map(x=>'<div class="ist"><div class="t"><div class="a">'+esc(x.nama)+(x.mirip?' <span class="chip ok">mirip</span>':'')+'</div><div class="b mut">'+esc(isiSeri(x))+'</div></div><button class="btn" data-ambil="'+esc(x.nama)+'">Ambil</button></div>').join("")+
    '<div class="mut kecil" style="margin-top:6px">Hanya yang belum ada yang ditambahkan: istilah dan profil tokoh milik game ini tidak ditimpa. Profil dan gaya dari koreksimu hanya dibawa untuk tokoh yang juga muncul di game ini.</div></div>';
  h+='<div class="judulb"><span>Ringkasan cerita &amp; tokoh</span></div><div class="kartu">'+
    (d.ada_ringkasan?'<div class="kecil" style="white-space:pre-wrap">'+esc(d.cerita.length>360?d.cerita.slice(0,360)+"…":d.cerita||"(ringkasan kosong)")+'</div><div class="mut kecil" style="margin-top:6px">'+d.tokoh+' tokoh tercatat. AI membaca ringkasan ini agar gaya bicara & kata ganti tiap tokoh tepat.</div>'
      :'<div class="mut kecil">Belum ada. Ringkasan dibuat otomatis oleh AI di awal terjemahan, atau tekan tombol di bawah. Isinya: inti cerita, hubungan antar tokoh, dan cara bicara tiap tokoh.</div>')+
    '<div class="baris" style="margin-top:10px">'+((d.ada_ringkasan||d.diekstrak)?'<button class="btn" id="iTokoh">Profil tokoh</button>':'')+(d.ada_ringkasan?'<button class="btn" id="iRingEdit">'+ik("edit",18)+'Lihat / ubah</button>':'')+
    (d.diekstrak?'<button class="btn" id="iRingAI">'+ik("kilat",18)+(d.ada_ringkasan?'Buat ulang':'Buat dengan AI')+'</button>':'')+'</div></div>';
  $("rIsi").innerHTML=h;
  const simpan=(baru,psn)=>{try{oct("istilah_simpan",[s.folder,baru]);pesan(psn);tutupLembar();rRuang()}catch(e){kabar(e.message)}};
  const edit=i=>{
    const x=i==null?{asli:"",tl:"",auto:false}:it[i],tetap=!!x.kunci||x.tl==="=",penuh=x.kunci==="penuh"||x.kunci_tl==="penuh",adaK=tetap||!!x.kunci_tl;
    lembar(i==null?"Tambah istilah":"Ubah istilah",
      '<label class="mut kecil">Teks asli di game (persis, misalnya huruf Jepang)</label><input class="isian" id="eAsli" value="'+esc(x.asli)+'" autocomplete="off">'+
      '<label class="mut kecil">Terjemahan yang wajib dipakai</label><input class="isian" id="eTl" value="'+esc(tetap?"":x.tl)+'" autocomplete="off"'+(tetap?' disabled':'')+'>'+
      '<label class="cek"><input type="checkbox" id="eTetap"'+(tetap?' checked':'')+'><span>Biarkan persis seperti aslinya (tidak diterjemahkan), cocok untuk nama yang sudah berhuruf Latin.</span></label>'+
      '<div id="eKunci"><div class="pilih" id="eJenis" style="margin:4px 0 6px"><button data-v="">Biasa</button><button data-v="label">Kunci label</button><button data-v="penuh">Kunci utuh</button></div>'+
      '<div class="mut kecil" id="eKet"></div>'+
      '<div id="ePadBox"><label class="mut kecil">Padanan di kalimat (opsional, pisahkan dengan /)</label><input class="isian" id="ePad" value="'+esc((x.padanan||[]).join("/"))+'" placeholder="mis. kabur/lari" autocomplete="off"></div></div>'+
      '<div class="baris"><button class="btn p" id="eSimpan">Simpan</button>'+(i==null?'':'<button class="btn bahaya" id="eHapus">'+ik("hapus",18)+'Hapus</button>')+'</div>',
      el=>{
        let jenis=!adaK?"":penuh?"penuh":"label";
        const ketJenis=()=>{const t=$("eTetap").checked;if(t&&!jenis) jenis="label";$("eJenis").querySelector('[data-v=""]').style.display=t?"none":"";
          $("eKet").textContent=jenis==="penuh"?"Selalu ditulis sama di mana pun, termasuk di dialog. Cocok untuk nama tokoh.":jenis==="label"?(t?"Tetap asli di menu, perintah, dan nama item, atau bila disebut sebagai menu (mis. [Escape]). Di dialog diterjemahkan sesuai konteks.":"Terjemahan ini wajib di menu, perintah, dan nama item. Di dialog boleh disesuaikan konteks."):"Terjemahan ini dipakai di semua teks.";$("ePadBox").style.display=t&&jenis==="label"?"":"none";$("eJenis").querySelectorAll("button").forEach(b=>b.classList.toggle("on",b.getAttribute("data-v")===jenis))};
        ketJenis();
        $("eJenis").querySelectorAll("button").forEach(b=>b.onclick=()=>{jenis=b.getAttribute("data-v");ketJenis()});
        $("eTetap").onchange=function(){$("eTl").disabled=this.checked;ketJenis()};
        $("eSimpan").onclick=async()=>{
          const pad=$("ePad").value.split("/").map(v=>v.trim()).filter(Boolean).join("/");
          const a=$("eAsli").value.trim(),t=$("eTetap").checked?("= ["+jenis+"]"+(jenis==="label"&&pad?" | "+pad:"")):$("eTl").value.trim();
          if(!a){pesan("Teks asli belum diisi");return}
          if(a.includes("=")){pesan("Teks asli tidak boleh memuat tanda =");return}
          if(it.some((y,j)=>j!==i&&y.asli.toLowerCase()===a.toLowerCase())&&!await tanya("'"+a+"' sudah ada di daftar. Ganti yang lama?",{ok:"Ganti"})) return;
          let baru=it.slice();
          if(i==null) baru.push({asli:a,tl:t,auto:false,kunci_tl:$("eTetap").checked?"":jenis}); else baru[i]={asli:a,tl:t,auto:x.auto&&!jenis,kunci_tl:$("eTetap").checked?"":jenis};
          const k=i==null?baru.length-1:i;
          baru=baru.filter((y,j)=>j===k||y.asli.toLowerCase()!==a.toLowerCase());
          simpan(baru,"Istilah disimpan");
        };
        if($("eHapus")) $("eHapus").onclick=async()=>{if(!await tanya("Hapus '"+x.asli+"' dari daftar?",{ok:"Hapus",bahaya:true})) return;simpan(it.filter((_,j)=>j!==i),"Istilah dihapus")};
        if(i==null) setTimeout(()=>$("eAsli").focus(),250);
      });
  };
  $("iTambah").onclick=()=>edit(null);
  $("rIsi").querySelectorAll("[data-ambil]").forEach(b=>b.onclick=()=>{try{const r=oct("istilah_ambil",[s.folder,b.getAttribute("data-ambil")]);const bag=[r.jumlah?r.jumlah+" istilah":"",r.tokoh?r.tokoh+" profil tokoh":"",r.pelajaran?"gaya "+r.pelajaran+" tokoh":""].filter(Boolean);pesan(bag.length?bag.join(", ")+" ditambahkan":"Tidak ada yang baru");rRuang()}catch(e){kabar(e.message)}});
  $("rIsi").querySelectorAll("[data-i]").forEach(b=>b.onclick=()=>{const i=+b.getAttribute("data-i");
    if(!mode){edit(i);return}
    const k=it[i].asli;if(pil.has(k)) pil.delete(k);else pil.add(k);
    const c=b.querySelector(".pil");if(c) c.checked=pil.has(k);
    $("iJml").textContent=pil.size+" dipilih";$("iKunciB").disabled=$("iHapusB").disabled=!pil.size;
    $("iSemua").textContent=tampil.every(([x])=>pil.has(x.asli))?"Batal pilih semua":"Pilih semua ("+tampil.length+")"});
  if($("iPilih")) $("iPilih").onclick=()=>{S.istMode=true;pil.clear();rRuang()};
  if($("iSelesai")) $("iSelesai").onclick=()=>{S.istMode=false;pil.clear();rRuang()};
  if($("iSemua")) $("iSemua").onclick=()=>{const semua=tampil.every(([x])=>pil.has(x.asli));tampil.forEach(([x])=>semua?pil.delete(x.asli):pil.add(x.asli));rRuang()};
  const simpanBanyak=(baru,psn)=>{try{oct("istilah_simpan",[s.folder,baru]);pil.clear();S.istMode=false;pesan(psn);rRuang()}catch(e){kabar(e.message)}};
  if($("iKunciB")) $("iKunciB").onclick=()=>{if(pil.size) lembarKunci(s.folder,it.filter(x=>pil.has(x.asli)).map(x=>({asli:x.asli,tl:x.tl})),()=>{pil.clear();S.istMode=false;rRuang()})};
  if($("iHapusB")) $("iHapusB").onclick=async()=>{const n=pil.size;if(!n) return;
    if(!await tanya("Hapus "+n+" istilah dari daftar?",{ok:"Hapus",bahaya:true})) return;
    simpanBanyak(it.filter(x=>!pil.has(x.asli)),n+" istilah dihapus")};
  if($("iCari")) $("iCari").oninput=function(){S.cariIst=this.value;const p=this.selectionStart;rRuang();const c=$("iCari");c.focus();c.setSelectionRange(p,p)};
  if($("iUsul")) $("iUsul").onclick=()=>jalankan("istilah",[S.game,"1"],"Cari usulan istilah");
  if($("iUsulAI")) $("iUsulAI").onclick=()=>jalankan("istilah",[S.game,"2"],"Usulan istilah + AI");
  if($("iRingAI")) $("iRingAI").onclick=()=>jalankan("istilah",[S.game,"6"],"Ringkasan cerita & tokoh");
  if($("iTokoh")) $("iTokoh").onclick=()=>profilTokoh(s.folder);
  if($("iRingEdit")) $("iRingEdit").onclick=()=>{
    let t;try{t=oct("baca",[d.ringkasan])}catch(e){pesan(e.message);return}
    lembar("Ringkasan cerita & tokoh",'<div class="mut kecil">Bagian atas: ringkasan cerita. Di bawah baris <b>TOKOH:</b> satu tokoh per baris, bentuknya <code>nama asli -&gt; nama Latin | keterangan (gaya bicara)</code>.</div>'+
      '<textarea class="isian" id="eRing" spellcheck="false">'+esc(t)+'</textarea><button class="btn p lebar" id="eRingSimpan">Simpan</button>',
      ()=>{$("eRingSimpan").onclick=()=>{try{oct("tulis",[d.ringkasan,$("eRing").value]);pesan("Ringkasan disimpan");tutupLembar();rRuang()}catch(e){kabar(e.message)}}});
  };
  return true;
}
function tampilMutu(s,d){
  S.mutuD=d;
  const ulang=k=>!["kode","ui"].includes(k);
  let h=d.bermasalah?'<div class="pesan am"><b>'+d.bermasalah+'</b> dari '+d.jumlah+' kalimat perlu dicek. Buka kelompok di bawah, lalu <b>ketuk kalimat</b> untuk membetulkannya langsung.'+tny("cepat")+'</div>'
    :'<div class="pesan ok"><b>Semua baik ✓</b> Tidak ada masalah yang terdeteksi pada '+d.jumlah+' kalimat.</div>';
  if(!d.istilah) h+='<div class="mut kecil" style="margin:-4px 2px 12px">Tips: isi <b>Istilah wajib</b> agar nama tokoh juga ikut dicek.</div>';
  /* hasil Terjemahkan ulang terakhir: ditampilkan dulu (sebelum → sesudah), termasuk yang tidak berubah */
  const u=d.ulang;
  if(u&&u.item&&u.item.length){
    const lbl={sama:["wr","tidak berubah"],masih:["am","berubah, masih perlu dicek"],lolos:["ok","berubah, lolos cek"],dikembalikan:["mut","dikembalikan ke yang lama"]};
    h+='<details class="kartu" id="mUlang" open><summary><span class="t"><b>Hasil terjemahan ulang</b><div class="mut kecil">'+
      u.lolos+' berubah &amp; lolos · '+u.masih+' masih perlu dicek · '+u.sama+' tidak berubah ('+esc(u.waktu)+')</div></span>'+ik("kanan",18)+'</summary><div class="isi">'+
      (u.sama?'<div class="pesan am kecil" style="margin-bottom:8px">'+u.sama+' kalimat tidak berubah (AI gagal atau hasilnya sama). Ketuk untuk membetulkan sendiri.</div>':'')+
      u.item.map((x,i)=>{const l=lbl[x.status]||lbl.sama;return '<div class="mbar" data-ui="'+i+'"><div class="o">'+esc(x.asli)+'</div>'+
        (x.status==="sama"||x.status==="dikembalikan"?'<div class="tl">= '+esc(x.sesudah||"(kosong)")+'</div>':
          '<div class="mut kecil" style="text-decoration:line-through">'+esc(x.sebelum||"(kosong)")+'</div><div class="tl">→ '+esc(x.sesudah||"(kosong)")+'</div>')+
        '<div class="c"><span class="lenc '+l[0]+'">'+l[1]+'</span>'+(x.masalah&&x.masalah.length?' '+esc(x.masalah.join(", ")):'')+'</div>'+
        (x.status==="lolos"||x.status==="masih"?'<button class="btn kecil" data-ulama="'+i+'" style="margin-top:6px">Pakai yang lama</button>':'')+'</div>'}).join("")+
      (u.jumlah>u.item.length?'<div class="mut kecil" style="padding-top:8px">…dan '+(u.jumlah-u.item.length)+' lainnya.</div>':'')+
      '<button class="btn lebar" id="mUlangTutup" style="margin-top:8px">Sudah dicek, sembunyikan</button></div></details>';
  }
  d.kelompok.forEach((g,gi)=>{
    h+='<details class="kartu mkel'+(g.kode==="kode"?" wr":"")+'" data-kk="'+esc(g.kode)+'"'+(d.kelompok.length===1||(S.mutuBuka||{})[g.kode]?" open":"")+'><summary><span class="n">'+g.jumlah+'</span><span class="t"><b>'+esc(g.judul)+'</b><div class="mut kecil">'+esc(g.ket)+'</div></span>'+ik("kanan",18)+'</summary><div class="isi">'+
      (ulang(g.kode)?'<button class="btn lebar" data-ulang="'+esc(g.kode)+'" style="margin-bottom:6px">'+ik("kilat",18)+'Terjemahkan ulang '+g.jumlah+' kalimat ini dengan AI</button>':'')+
      '<div class="baris mpilih" data-pb="'+gi+'" style="margin-bottom:6px"><button class="btn" data-pmode="'+gi+'">Pilih beberapa</button></div>'+
      g.item.map((x,i)=>'<div class="mbar" data-g="'+gi+'" data-i="'+i+'"><div class="o"><input type="checkbox" class="mcek" data-cg="'+gi+'" data-ci="'+i+'" style="display:none;width:20px;height:20px;vertical-align:middle;margin:0 8px 0 0">'+esc(x.asli)+'</div><div class="tl">→ '+esc(x.tl||"(kosong)")+'</div>'+(x.cat?'<div class="c">'+esc(x.cat)+'</div>':'')+'</div>').join("")+
      (g.jumlah>g.item.length?'<div class="mut kecil" style="padding-top:8px">…dan '+(g.jumlah-g.item.length)+' lainnya. Betulkan yang ini dulu lalu buka lagi.</div>':'')+'</div></details>';
  });
  h+='<div class="judulb"><span>Perbaikan cepat</span></div>';
  if(d.kelompok.some(g=>ulang(g.kode)&&g.kode!=="panjang")) h+=lk("u",ik("kilat"),"Terjemahkan ulang semua yang bermasalah","Hanya kalimat bermasalah yang dikirim ke AI (hemat kuota). Kalau gagal, terjemahan lama tetap dipakai.","utama");
  if(d.poles_masalah) h+=lk("pb",ik("edit"),"Batalkan hasil poles yang bermasalah ("+d.poles_masalah+")","Baris yang setelah dipoles memunculkan temuan baru, atau yang sudah kamu betulkan sendiri lalu tertimpa Poles. Daftarnya ditampilkan dulu.");
  h+=lk("g",ik("edit"),"Bersihkan salinan teks asli","Menghapus terjemahan yang hanya berisi salinan teks asli (mis. \"asli -> terjemahan\"), supaya bisa diterjemahkan ulang.");
  h+='<div class="mut kecil">Kelompok <b>Kode game berbeda</b> harus dibetulkan sendiri di editor: kode seperti <code>\\C[2]</code> atau <code>\\N[1]</code> harus sama persis dengan teks asli.</div>';
  $("rIsi").innerHTML='<div id="mutuIsi" data-game="'+esc(S.game)+'">'+h+'</div>';
  $("rIsi").querySelectorAll("details[data-kk]").forEach(el=>el.ontoggle=()=>{S.mutuBuka=S.mutuBuka||{};S.mutuBuka[el.getAttribute("data-kk")]=el.open});
  /* pilih banyak / pilih semua per kelompok: terjemahkan ulang atau biarkan asli sekaligus */
  const mode={};
  const terpilih=gi=>[...$("rIsi").querySelectorAll('.mcek[data-cg="'+gi+'"]:checked')].map(c=>d.kelompok[gi].item[+c.getAttribute("data-ci")]);
  const barPilih=gi=>{
    const el=$("rIsi").querySelector('[data-pb="'+gi+'"]'),g=d.kelompok[gi];
    $("rIsi").querySelectorAll('.mcek[data-cg="'+gi+'"]').forEach(c=>{c.style.display=mode[gi]?"inline-block":"none";if(!mode[gi]) c.checked=false});
    if(!mode[gi]){el.innerHTML='<button class="btn" data-pmode="'+gi+'">Pilih beberapa</button>';el.querySelector("[data-pmode]").onclick=ev=>{ev.stopPropagation();mode[gi]=true;barPilih(gi)};return}
    const n=terpilih(gi).length,semua=n===g.item.length;
    el.innerHTML='<button class="btn" data-psemua>'+(semua?"Batal pilih semua":"Pilih semua ("+g.item.length+")")+'</button>'+
      (ulang(g.kode)?'<button class="btn p" data-pulang'+(n?'':' disabled')+'>'+ik("kilat",18)+'Terjemahkan ulang ('+n+')</button>':'')+
      '<button class="btn" data-pbenar'+(n?'':' disabled')+'>'+ik("cek",18)+'Sudah benar ('+n+')</button><button class="btn" data-pasli'+(n?'':' disabled')+'>Biarkan asli ('+n+')</button><button class="btn" data-ptutup>Selesai</button>'+
      (g.jumlah>g.item.length?'<div class="mut kecil" style="width:100%">Pilih semua hanya mencakup '+g.item.length+' kalimat yang tampil. Untuk semua '+g.jumlah+', pakai tombol Terjemahkan ulang di atas.</div>':'');
    el.querySelector("[data-psemua]").onclick=ev=>{ev.stopPropagation();$("rIsi").querySelectorAll('.mcek[data-cg="'+gi+'"]').forEach(c=>c.checked=!semua);barPilih(gi)};
    el.querySelector("[data-ptutup]").onclick=ev=>{ev.stopPropagation();mode[gi]=false;barPilih(gi)};
    if(el.querySelector("[data-pulang]")) el.querySelector("[data-pulang]").onclick=ev=>{ev.stopPropagation();const x=terpilih(gi);if(x.length) jalankan("ulang_pilihan",[S.game,x.map(y=>y.id)],"Terjemahkan ulang "+x.length+" kalimat terpilih")};
    el.querySelector("[data-pbenar]").onclick=async ev=>{ev.stopPropagation();const x=terpilih(gi);if(!x.length) return;
      try{const r=await octLatar("mutu_benar",[S.game,x.map(y=>y.id)]);pesan(r.jumlah+" kalimat ditandai sudah benar");rRuang()}catch(e){kabar(e.message)}};
    el.querySelector("[data-pasli]").onclick=async ev=>{ev.stopPropagation();const x=terpilih(gi);if(!x.length) return;
      if(!await tanya(x.length+" kalimat dibiarkan seperti aslinya dan masuk kamus jangan diterjemahkan game ini (tidak diambil lagi saat Ambil teks berikutnya).",{ok:"Biarkan asli"})) return;
      try{const r=oct("mutu_biarkan",[S.game,x.map(y=>y.id)]);pesan(r.baris+" kalimat dibiarkan asli"+(r.kamus?", "+r.kamus+" masuk kamus":"")+". Jalankan langkah 3 agar masuk ke game.");rRuang()}catch(e){kabar(e.message)}};
  };
  $("rIsi").querySelectorAll("[data-pmode]").forEach(b=>b.onclick=ev=>{ev.stopPropagation();const gi=+b.getAttribute("data-pmode");mode[gi]=true;barPilih(gi)});
  $("rIsi").querySelectorAll(".mcek").forEach(c=>c.onclick=ev=>{ev.stopPropagation();barPilih(+c.getAttribute("data-cg"))});
  $("rIsi").querySelectorAll("[data-g]").forEach(b=>b.onclick=()=>{const gi=+b.getAttribute("data-g");
    if(mode[gi]){const c=b.querySelector(".mcek");c.checked=!c.checked;barPilih(gi);return}
    const g=d.kelompok[gi];editCepat(s,g,g.item[+b.getAttribute("data-i")])});
  if(u&&$("mUlang")){
    const gU={kode:"ulang",judul:"Hasil terjemahan ulang"};
    $("rIsi").querySelectorAll("[data-ui]").forEach(b=>b.onclick=()=>{const x=u.item[+b.getAttribute("data-ui")];editCepat(s,gU,Object.assign({},x,{tl:x.sesudah}))});
    $("rIsi").querySelectorAll("[data-ulama]").forEach(b=>b.onclick=ev=>{ev.stopPropagation();const x=u.item[+b.getAttribute("data-ulama")];
      let r;try{r=oct("mutu_ulang_lama",[S.game,x.id])}catch(e){kabar(e.message);return}
      pesan(r.berubah?"Terjemahan lama dipakai lagi. Jalankan langkah 3 agar masuk ke game.":"Tidak ada perubahan");rRuang()});
    $("mUlangTutup").onclick=()=>{try{oct("mutu_ulang_tutup",[S.game])}catch(e){kabar(e.message);return}rRuang()};
  }
  $("rIsi").querySelectorAll("[data-ulang]").forEach(b=>b.onclick=ev=>{ev.stopPropagation();const k=b.getAttribute("data-ulang");jalankan("istilah",[S.game,"5",[k]],"Terjemahkan ulang: "+d.kelompok.find(g=>g.kode===k).judul)});
  $("rIsi").querySelectorAll("[data-p]").forEach(b=>b.onclick=()=>{
    const p=b.getAttribute("data-p");
    if(p==="pb"){polesBermasalah();return}
    if(p==="u") jalankan("istilah",[S.game,"5",d.kelompok.map(g=>g.kode).filter(k=>ulang(k)&&k!=="panjang")],"Terjemahkan ulang yang bermasalah");
    else jalankan("istilah",[S.game,"4"],"Bersihkan salinan teks asli");
  });
  return true;
}
/** Cek mutu: hasil Poles yang menambah temuan / menimpa perbaikan sendiri, dikembalikan ke teks sebelum dipoles. */
function polesBermasalah(){
  let xs;try{xs=oct("poles_masalah",[S.game])}catch(e){kabar(e.message);return}
  if(!xs.length){pesan("Tidak ada hasil poles yang bermasalah");rRuang();return}
  lembar("Hasil poles yang bermasalah",'<div class="mut kecil" style="margin-bottom:8px">'+xs.length+' baris. Yang dicentang dikembalikan ke teks sebelum dipoles (perbaikanmu sendiri ikut kembali). Hasil poles lain tetap dipakai.</div>'+
    '<div class="baris" style="margin-bottom:6px"><button class="btn" id="pbSemua">Batal pilih semua</button></div>'+
    xs.map((x,i)=>'<label class="mbar" style="display:block"><div class="o"><input type="checkbox" class="pbc" data-i="'+i+'" checked style="width:20px;height:20px;vertical-align:middle;margin:0 8px 0 0">'+esc(x.asli)+'</div>'+
      '<div class="mut kecil">Sekarang: '+esc(x.sekarang||"(kosong)")+'</div><div class="tl">↺ '+esc(x.lama||"(kosong)")+'</div><div class="c">'+esc(x.alasan.join("; "))+'</div></label>').join("")+
    '<button class="btn p lebar" id="pbOk" style="margin-top:8px">Kembalikan ('+xs.length+')</button>',
    ()=>{
      const cek=()=>[...document.querySelectorAll(".pbc")].filter(c=>c.checked).map(c=>xs[+c.getAttribute("data-i")].id);
      const segar=()=>{const n=cek().length;$("pbOk").textContent="Kembalikan ("+n+")";$("pbOk").disabled=!n;$("pbSemua").textContent=n===xs.length?"Batal pilih semua":"Pilih semua"};
      document.querySelectorAll(".pbc").forEach(c=>c.onchange=segar);
      $("pbSemua").onclick=()=>{const semua=cek().length===xs.length;document.querySelectorAll(".pbc").forEach(c=>c.checked=!semua);segar()};
      $("pbOk").onclick=()=>{const ids=cek();if(!ids.length) return;
        let r;try{r=oct("poles_kembalikan",[S.game,ids])}catch(e){kabar(e.message);return}
        tutupLembar();pesan(r.jumlah+" baris dikembalikan ke teks sebelum dipoles. Jalankan langkah 3 agar masuk ke game.");rRuang()};
    });
}
async function bukaPlugin(segar){
  lembar("Plugin engine tambahan",'<div class="mut">Memuat daftar…</div>');
  let ds;try{ds=await octLatar("plugin_daftar",[!!segar])}catch(e){$("lIsi").innerHTML='<div class="pesan wr">'+esc(e.message)+'</div>';return}
  const tpl=ds.filter(v=>v.jenis==="templat_apk"),luar=ds.filter(v=>v.jenis==="pemutar_luar");
  let h='<div class="mut kecil" style="margin-bottom:8px">Plugin tidak ikut di dalam aplikasi. Unduh hanya yang kamu pakai; bisa dihapus kapan saja untuk melegakan ruang.</div>';
  h+='<div class="judulb"><span>Buat APK mandiri</span></div>';
  h+=tpl.map(v=>{
    const segera=v.status==="segera";
    return '<div class="kartu" style="margin-bottom:8px"><div class="baris" style="align-items:center"><b style="flex:1">'+esc(v.nama)+(v.versi?' <span class="mut kecil">'+esc(v.versi)+'</span>':'')+'</b><span class="lenc '+(v.terpasang?'ok':segera?'mr':'')+'">'+(v.terpasang?'terpasang · '+esc(v.ukuran):segera?'segera':'belum')+'</span></div>'+
      '<div class="mut kecil">'+esc(segera?(v.alasan||""):(v.fungsi||""))+(v.engine&&v.engine.length?' <br>Engine: '+esc(v.engine.join(", ")):'')+(v.lisensi?' · '+esc(v.lisensi):'')+'</div>'+
      (segera?'':'<div class="baris" style="margin-top:6px">'+(v.terpasang?'<button class="btn kecil" data-hapus="'+v.id+'">Hapus</button>':
        (v.bisa_unduh?'<button class="btn p kecil" data-unduh="'+v.id+'">Unduh'+(v.ukuran_mb?' ('+v.ukuran_mb+' MB)':'')+'</button>':'')+'<button class="btn kecil" data-berkas="'+v.id+'">Pilih berkas APK</button>'+
        (v.sumber?'<button class="btn kecil" data-url="'+esc(v.sumber)+'">Situs</button>':''))+'</div>')+'</div>'}).join("");
  const tv=ds.filter(v=>v.jenis==="templat_versi"||v.jenis==="templat_pengguna");
  if(tv.length) h+='<div class="judulb"><span>Porting (templat per versi)</span></div>'+tv.map(v=>'<div class="kartu" style="margin-bottom:8px"><div class="baris" style="align-items:center"><b style="flex:1">'+esc(v.nama)+'</b><span class="lenc '+(v.terpasang?'ok':'mut')+'">'+(v.terpasang?'terpasang · '+esc(v.ukuran):v.jenis==="templat_pengguna"?'dari kamu':'otomatis')+'</span></div>'+
    '<div class="mut kecil">'+esc(v.fungsi||"")+(v.lisensi?' · '+esc(v.lisensi):'')+'</div>'+
    (v.versi_terpasang&&v.versi_terpasang.length?'<div class="mut kecil">Versi terpasang: '+esc(v.versi_terpasang.join(", "))+'</div>':'')+
    (v.jenis==="templat_versi"?'<div class="mut kecil">Diunduh otomatis sesuai versi game saat Porting.</div>':'<div class="mut kecil">Dipilih saat Porting.</div>')+
    (v.terpasang?'<div class="baris" style="margin-top:6px"><button class="btn kecil" data-hapus="'+v.id+'">Hapus semua versi</button></div>':'')+'</div>').join("");
  h+='<div class="judulb"><span>Pemutar terpisah</span></div>'+luar.map(kartuPemutar).join("");
  h+='<div class="baris" style="margin-top:8px"><button class="btn kecil" id="plSegar">Perbarui daftar</button></div>';
  $("lIsi").innerHTML=h;const el=$("lIsi");
  pasangTombolPemutar(el);
  el.querySelector("#plSegar").onclick=()=>bukaPlugin(true);
  el.querySelectorAll("[data-unduh]").forEach(b=>b.onclick=()=>{tutupLembar&&tutupLembar();jalankan("plugin_pasang",[b.dataset.unduh],"Mengunduh plugin")});
  el.querySelectorAll("[data-berkas]").forEach(b=>b.onclick=()=>{
    window._tungguBerkas=(path,psn)=>{if(!path){if(psn) pesan(psn);return}jalankan("plugin_pasang",[b.dataset.berkas,path],"Memasang plugin")};
    pesan("Pilih berkas APK pemutarnya");OCT.pilihBerkas()});
  el.querySelectorAll("[data-hapus]").forEach(b=>b.onclick=async()=>{if(!await tanya("Hapus plugin ini? Bisa diunduh lagi nanti.",{ok:"Hapus",bahaya:true})) return;
    try{pesan(oct("plugin_hapus",[b.dataset.hapus])+" lega");bukaPlugin()}catch(e){pesan(e.message)}});
}
async function periksaPorting(g){
  lembar("Porting: "+g.nama,'<div class="mut">Memeriksa '+esc(g.nama)+'…</div>');
  let r;try{r=await octLatar("porting_periksa",[g.path])}catch(e){$("lIsi").innerHTML='<div class="pesan wr">'+esc(e.message)+'</div>';return}
  const pt=PUTUSAN[r.putusan]||PUTUSAN.tidak,daftar=(a,k)=>a&&a.length?'<div class="pesan '+k+'"><ul style="margin:0;padding-left:18px">'+a.map(x=>'<li>'+esc(x)+'</li>').join("")+'</ul></div>':'';
  let h='<div class="kartu"><div class="baris" style="align-items:center"><b style="flex:1">'+esc(r.nama_engine)+(r.versi?' <span class="mut kecil">'+esc(r.versi)+'</span>':'')+'</b><span class="lenc '+pt[0]+'">'+pt[1]+'</span></div>'+
    '<div class="mut kecil">'+(r.jalur_nama?'Jalur: '+esc(r.jalur_nama):'')+(r.ukuran_teks?' · '+esc(r.ukuran_teks):'')+'</div>'+(r.kontrol?'<div class="mut kecil">Kontrol: '+esc(r.kontrol)+'</div>':'')+'</div>';
  h+=daftar(r.alasan,"wr")+daftar(r.peringatan,"am")+daftar(r.info,"ok");
  const bisa=r.putusan!=="tidak";
  if(bisa&&r.jalur==="pemutar") h+='<div class="judulb"><span>Mainkan dengan pemutar</span></div>'+(r.pemutar_info||[]).map(kartuPemutar).join("");
  else if(bisa&&r.jalur==="renpy") h+='<div class="pesan am">Ren\'Py memakai <b>templat</b> mesin Ren\'Py '+esc(r.versi||"?")+' (sudah berisi loader terjemahan NgertiGame). Templat dibuat oleh GitHub Actions (alur <b>Templat Ren\'Py</b>) dan diunduh otomatis; bila versi persis belum ada, dipakai versi terdekat yang lebih baru dalam generasi yang sama.</div>'+
    '<button class="btn p lebar" id="ptBuat">'+ik("android",18)+'Buat APK (unduh templat otomatis)</button>'+
    '<div class="baris" style="margin-top:6px"><button class="btn kecil" id="ptTemplat">Pakai templat buatan sendiri</button><button class="btn kecil" id="ptAlur">Buka alur Templat Ren\'Py</button></div>'+
    ((r.pemutar_info||[]).length?'<div class="judulb"><span>Atau mainkan tanpa APK</span></div>'+(r.pemutar_info||[]).map(kartuPemutar).join(""):'');
  else if(bisa) h+='<button class="btn p lebar" id="ptBuat">'+ik("android",18)+'Buat APK</button>'+(r.jalur==="godot"?'<div class="mut kecil" style="margin-top:6px">Godot: templat resmi versi yang sama (±90 MB) diunduh sekali bila belum ada.</div>':'');
  if(bisa&&r.jalur!=="pemutar") h+='<div class="kartu kecil" style="margin-top:8px"><b>Game hasil porting error atau tertutup sendiri?</b><br>'+
    'Simpan log (logcat) ke berkas teks. '+
    'Pilih berkas lognya: aplikasi mencari penyebab umum lalu AI menjelaskan langkah perbaikannya.<div class="baris" style="margin-top:6px"><button class="btn kecil" id="ptLog">Baca log error (AI)</button></div></div>';
  h+='<div class="baris" style="margin-top:8px"><button class="btn kecil" id="ptKembali">Kembali</button></div>';
  $("lIsi").innerHTML=h;const el=$("lIsi");pasangTombolPemutar(el);
  if($("ptAlur")) $("ptAlur").onclick=()=>OCT.bukaTautan("https://github.com/Eka-Maulana/NgertiGame/actions/workflows/templat-renpy.yml");
  if($("ptLog")) $("ptLog").onclick=()=>{window._tungguBerkas=(path,psn)=>{if(!path){if(psn) pesan(psn);return}jalankan("porting_log",[path,g.path],"Baca log porting")};
    pesan("Pilih berkas log (.txt)");OCT.pilihBerkas()};
  $("ptKembali").onclick=bukaPorting;
  const opsi=()=>{const t=muatTataPad();return t?{pad:true,tata_letak:t}:{}};
  if($("ptBuat")) $("ptBuat").onclick=()=>jalankan("porting",[g.path,r.jalur,Object.assign({unduh:true},opsi())],"Buat APK");
  const nmT="Ren'Py";
  if($("ptTemplat")) $("ptTemplat").onclick=()=>{window._tungguBerkas=(path,psn)=>{if(!path){if(psn) pesan(psn);return}jalankan("porting",[g.path,r.jalur,Object.assign({templat:path},opsi())],"Buat APK "+nmT)};
    pesan("Pilih APK templat "+nmT);OCT.pilihBerkas()};
}
function muatTataPad(){try{const t=JSON.parse(localStorage.getItem("tataPad")||"null");return t&&t.tombol?t:null}catch(e){return null}}
function cekTata(t,rasio){const p=[],r=Math.min(rasio,1)*t.ukuran*0.5,ps=t.tombol.filter(b=>b.tampil!==false).map(b=>[b.id,b.x*rasio,b.y]);
  if(t.ukuran<0.09) p.push("Tombol kecil: susah ditekan di HP layar kecil.");
  ps.forEach((a,i)=>{if(a[1]-r<0||a[1]+r>rasio||a[2]-r<0||a[2]+r>1) p.push("Tombol "+a[0]+" terpotong tepi layar.");
    ps.slice(i+1).forEach(b=>{if(Math.hypot(a[1]-b[1],a[2]-b[2])<2*r*0.9) p.push("Tombol "+a[0]+" dan "+b[0]+" bertumpuk.")})});
  if(rasio>2) ps.forEach(a=>{if(a[1]-r<rasio*0.04) p.push("Tombol "+a[0]+" dekat poni/lubang kamera.")});
  return p}
function bukaTataPad(){
  let t=JSON.parse(JSON.stringify(muatTataPad()||TATA_BAWAAN)),rasio=16/9;
  const h='<div class="mut kecil">Seret tombol untuk memindahkan. Ketuk dua kali untuk menyembunyikan/menampilkan. Dipakai untuk APK Godot &amp; LÖVE yang dibuat berikutnya.</div>'+
    '<div class="pilih" id="tpRasio" style="margin:8px 0"><button data-r="1.7778" class="on">16:9</button><button data-r="2.2222">20:9 (poni)</button><button data-r="1.3333">4:3</button></div>'+
    '<div id="tpLayar" style="position:relative;width:100%;background:#1d2330;border-radius:10px;overflow:hidden;touch-action:none"></div>'+
    '<label class="mut kecil" style="display:block;margin-top:8px">Ukuran <input type="range" id="tpUk" min="0.06" max="0.25" step="0.01" style="width:100%"></label>'+
    '<label class="mut kecil" style="display:block">Tembus pandang <input type="range" id="tpTr" min="0.1" max="0.9" step="0.05" style="width:100%"></label>'+
    '<div id="tpCek" style="margin-top:6px"></div><div class="baris" style="margin-top:8px"><button class="btn p" id="tpSimpan">Simpan</button><button class="btn" id="tpReset">Bawaan</button><button class="btn" id="tpKembali">Kembali</button></div>';
  lembar("Tata letak tombol layar",h);
  const L=$("tpLayar");
  function lukis(){L.style.aspectRatio=String(rasio);const W=L.clientWidth||300,H=W/rasio,rr=Math.min(W,H)*t.ukuran*0.5;
    let x='';if(rasio>2) x+='<div style="position:absolute;left:0;top:30%;width:'+(W*0.04)+'px;height:40%;background:#000;border-radius:0 8px 8px 0"></div>';
    x+=t.tombol.map((b,i)=>'<div data-tb="'+i+'" style="position:absolute;left:'+(b.x*W-rr)+'px;top:'+(b.y*H-rr)+'px;width:'+2*rr+'px;height:'+2*rr+'px;border-radius:50%;background:rgba(255,255,255,'+(b.tampil===false?0.08:t.transparan)+');color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:'+Math.max(10,rr*0.8)+'px;'+(b.tampil===false?'outline:1px dashed #fff8;':'')+'">'+esc(b.label)+'</div>').join("");
    L.innerHTML=x;$("tpUk").value=t.ukuran;$("tpTr").value=t.transparan;
    const p=cekTata(t,rasio);$("tpCek").innerHTML=p.length?'<div class="pesan am"><ul style="margin:0;padding-left:18px">'+p.map(z=>'<li>'+esc(z)+'</li>').join("")+'</ul></div>':'<div class="pesan ok">Tata letak aman di rasio ini.</div>'}
  let seret=null,ketuk=0;
  L.addEventListener("pointerdown",ev=>{const d=ev.target.closest("[data-tb]");if(!d) return;const i=+d.dataset.tb,now=Date.now();
    if(ketuk&&ketuk[0]===i&&now-ketuk[1]<350){t.tombol[i].tampil=t.tombol[i].tampil===false;ketuk=0;lukis();return}ketuk=[i,now];seret=i;L.setPointerCapture(ev.pointerId)});
  L.addEventListener("pointermove",ev=>{if(seret===null) return;const b=L.getBoundingClientRect();
    t.tombol[seret].x=Math.round(Math.min(1,Math.max(0,(ev.clientX-b.left)/b.width))*1000)/1000;t.tombol[seret].y=Math.round(Math.min(1,Math.max(0,(ev.clientY-b.top)/b.height))*1000)/1000;lukis()});
  L.addEventListener("pointerup",()=>{seret=null});
  $("tpRasio").onclick=ev=>{const b=ev.target.closest("button");if(!b) return;rasio=+b.dataset.r;$("tpRasio").querySelectorAll("button").forEach(z=>z.classList.toggle("on",z===b));lukis()};
  $("tpUk").oninput=e=>{t.ukuran=+e.target.value;lukis()};$("tpTr").oninput=e=>{t.transparan=+e.target.value;lukis()};
  $("tpSimpan").onclick=()=>{localStorage.setItem("tataPad",JSON.stringify(t));pesan("Tata letak disimpan");bukaPorting()};
  $("tpReset").onclick=()=>{t=JSON.parse(JSON.stringify(TATA_BAWAAN));localStorage.removeItem("tataPad");lukis()};
  $("tpKembali").onclick=bukaPorting;
  requestAnimationFrame(lukis);
}
function pilihJalur(judul,jenis,awal,cb){
  const buka=p=>{let d;try{d=oct("alat_jelajah",[p||""])}catch(e){pesan(e.message);return}
    const atas='<div class="mut kecil" style="overflow-wrap:anywhere;margin-bottom:6px">'+esc(d.path)+'</div><div class="baris" style="margin-bottom:8px">'+(d.induk?'<button class="btn" data-j="naik">'+ik("kiri")+'Naik</button>':'')+'<button class="btn" data-j="kerja">Folder kerja</button>'+(jenis!=="berkas"?'<button class="btn p" data-j="pakai">Pakai folder ini</button>':'')+'</div>';
    const fol=d.folder.map((f,i)=>'<div class="fol" data-f="'+i+'"><span style="color:var(--ac)">'+ik("folder")+'</span><span class="t">'+esc(f.nama)+'</span></div>').join("");
    const ber=jenis==="folder"?"":d.berkas.map((f,i)=>'<div class="fol" data-b="'+i+'"><span class="t">'+esc(f.nama)+' <span class="mut kecil">'+esc(f.ukuran)+'</span></span></div>').join("");
    lembar(judul,atas+fol+ber,root=>{
      root.querySelectorAll("[data-j]").forEach(b=>b.onclick=()=>{const j=b.getAttribute("data-j");if(j==="naik") buka(d.induk);else if(j==="kerja") buka(d.root);else{tutupLembar();cb(d.path)}});
      root.querySelectorAll("[data-f]").forEach(e=>e.onclick=()=>buka(d.folder[+e.getAttribute("data-f")].path));
      root.querySelectorAll("[data-b]").forEach(e=>e.onclick=()=>{tutupLembar();cb(d.berkas[+e.getAttribute("data-b")].path)});
    })};
  buka(awal||"");
}
function jalurHtml(id,label,isi,ket){return '<div class="aLbl">'+label+'</div><div class="aJalur"><input class="isian" id="'+id+'" value="'+esc(isi)+'" placeholder="'+esc(ket||"Ketik alamat atau tekan Pilih")+'"><button class="btn" data-pilih="'+id+'">Pilih</button></div>'}
function hasilHtml(){const h=A.hasil;if(!h||h.tab!==A.tab) return "";
  return '<div class="aHasil" id="aOut">'+esc(h.teks)+'</div><div class="baris"><button class="btn" id="aSalin">'+ik("salin")+'Salin hasil</button>'+(h.ujiable&&h.ujiable.length?'<button class="btn p" id="aUjiIni">Uji format ini</button>':'')+'</div><div class="mut kecil" style="margin-top:6px;overflow-wrap:anywhere">Laporan tersimpan di '+esc(h.laporan||"")+'</div>'}
async function jalanAlat(nama,arg,tab){
  const b=$("aJalan");if(b){b.disabled=true;b.textContent="Sedang berjalan…"}
  try{const r=await octLatar(nama,arg,d=>{if(b) b.textContent="Sedang berjalan… "+d+" dtk"});A.hasil=Object.assign({tab},r)}
  catch(e){A.hasil={tab,teks:"Gagal: "+e.message}}
  rAlat();
}
function rAlat(){
  $("aTab").innerHTML=A_TAB.map(([k,n])=>'<button data-t="'+k+'" class="'+(A.tab===k?"on":"")+'">'+n+'</button>').join("");
  $("aTab").querySelectorAll("[data-t]").forEach(b=>b.onclick=()=>{simpanIsianAlat();A.tab=b.getAttribute("data-t");rAlat()});
  let h="";const t=A.tab;
  if(t==="periksa") h='<div class="kartu"><div class="mut kecil">Lihat format, engine, SHA-256, dan kesehatan satu file, atau ringkasan satu folder: arsip rusak, isi terenkripsi (hanya dikenali, tidak dibuka), dan teks salah kode.</div>'+jalurHtml("aP","File atau folder",A.periksa)+'<button class="btn p lebar" id="aJalan">Periksa</button>'+hasilHtml()+'</div>';
  else if(t==="uji") h='<div class="kartu"><div class="mut kecil">Bongkar isi arsip, kemas ulang dengan cara yang sama seperti saat Inject, lalu bandingkan SHA-256 tiap file. Bisa untuk XP3 (Kirikiri), PCK (Godot), PAK (Unreal), bundle UnityFS, dan arsip .wolf (Wolf RPG). Pilih folder untuk menguji semua arsip di dalamnya.</div>'+jalurHtml("aU","Arsip atau folder",A.uji)+
    '<div class="aLbl">Yang diuji</div><select class="isian" id="aUMode"><option value="satu">Satu file acak</option><option value="acak">Beberapa file acak</option><option value="semua">Semua file</option></select>'+
    '<div class="baris"><div style="flex:1"><div class="aLbl">Jumlah (acak)</div><input class="isian" id="aUN" type="number" min="1" value="'+A.ujiN+'"></div><div style="flex:1"><div class="aLbl">Seed (kosong = acak)</div><input class="isian" id="aUSeed" value="'+esc(A.ujiSeed)+'"></div></div>'+
    '<div class="aLbl">Nama file tertentu (opsional)</div><input class="isian" id="aUNama" value="'+esc(A.ujiNama)+'" placeholder="mis. first.ks">'+
    '<div class="aLbl">Lewati file lebih besar dari (KB, 0 = tanpa batas)</div><input class="isian" id="aUBatas" type="number" min="0" value="'+A.ujiBatas+'">'+
    '<button class="btn p lebar" id="aJalan">Uji format</button>'+hasilHtml()+'</div>';
  else if(t==="pindai"){const g=S.games||[];
    h='<div class="kartu"><div class="mut kecil">Cari kode game yang berubah, baris yang terlalu panjang, terjemahan kosong, baris yang masih sama dengan aslinya, dan teks asli sama yang diterjemahkan berbeda. Batas panjang yang dipilih juga dipakai Cek mutu.</div>'+
    (g.length?'<div class="aLbl">Game</div><select class="isian" id="aG">'+g.map(x=>'<option value="'+esc(x.folder)+'"'+(x.folder===(A.pindai||S.game)?" selected":"")+'>'+esc(x.nama)+'</option>').join("")+'</select>'+
    '<div class="aLbl">Batas huruf per baris</div><select class="isian" id="aBatas">'+[30,40,50,60].map(n=>'<option'+(n===+A.batas?" selected":"")+'>'+n+'</option>').join("")+'</select><button class="btn p lebar" id="aJalan">Pindai</button>':'<div class="mut">Belum ada game.</div>')+hasilHtml()+'</div>'}
  else if(t==="banding") h='<div class="kartu"><div class="mut kecil">Bandingkan folder asli dengan folder hasil terjemahan: file yang berubah, baru, dan hilang. Isi folder salinan bila ingin file berubah dan baru disalin ke sana sebagai patch.</div>'+jalurHtml("aA","Folder asli",A.asli)+jalurHtml("aB","Folder terjemahan",A.ubah)+
    '<div class="aLbl">Abaikan (pola nama, pisahkan dengan koma)</div><input class="isian" id="aAbai" value="'+esc(A.abaikan)+'" placeholder="mis. *.log, save/*">'+jalurHtml("aS","Salin berubah + baru ke (opsional)",A.salin,"Kosongkan bila tidak perlu")+
    '<button class="btn p lebar" id="aJalan">Bandingkan</button>'+hasilHtml()+'</div>';
  else h='<div class="kartu">'+jalurHtml("aH","File",A.hex)+'<div class="baris"><div style="flex:1"><div class="aLbl">Offset</div><input class="isian" id="aOff" value="'+A.off+'"></div></div>'+
    '<div class="baris"><button class="btn" id="aMundur">'+ik("kiri")+'512 byte</button><button class="btn" id="aMaju">512 byte'+ik("kanan")+'</button><button class="btn p" id="aBuka">Buka</button></div>'+
    '<div class="aLbl" style="margin-top:10px">Cari</div><input class="isian" id="aCari" value="'+esc(A.cari)+'" placeholder="teks atau byte hex, mis. 58 50 33">'+
    '<div class="baris"><select class="isian" id="aCMode" style="flex:1;margin:0"><option value="utf8">UTF-8</option><option value="sjis">Shift-JIS</option><option value="utf16">UTF-16</option><option value="hex">Byte hex</option></select><button class="btn" id="aCariS">'+ik("kiri")+'</button><button class="btn" id="aCariB">Cari'+ik("kanan")+'</button></div><div id="aHexOut"></div></div>';
  $("aIsi").innerHTML=h;
  const mode=$("aUMode");if(mode) mode.value=A.ujiMode;const cm=$("aCMode");if(cm) cm.value=A.cariMode;
  $("aIsi").querySelectorAll("[data-pilih]").forEach(b=>b.onclick=()=>{const id=b.getAttribute("data-pilih");const jenis={aP:"keduanya",aU:"keduanya",aH:"berkas"}[id]||"folder";
    simpanIsianAlat();pilihJalur("Pilih "+(jenis==="berkas"?"file":jenis==="folder"?"folder":"file atau folder"),jenis,$(id).value,p=>{$(id).value=p;simpanIsianAlat();if(id==="aH"){A.off=0;A.temu=-1;rAlat();lihatHex()}})});
  if($("aSalin")) $("aSalin").onclick=()=>{if(OCT.salin) OCT.salin(A.hasil.teks);pesan("Hasil disalin")};
  if($("aUjiIni")) $("aUjiIni").onclick=()=>{A.uji=A.hasil.ujiable[0];A.tab="uji";rAlat()};
  const j=$("aJalan");
  if(j) j.onclick=()=>{simpanIsianAlat();
    if(t==="periksa"){if(!A.periksa) return pesan("Pilih file atau folder dulu");jalanAlat("alat_periksa",[A.periksa],t)}
    else if(t==="uji"){if(!A.uji) return pesan("Pilih arsip atau folder dulu");jalanAlat("alat_uji_format",[A.uji,A.ujiMode,+A.ujiN||5,A.ujiNama,+A.ujiBatas||0,A.ujiSeed],t)}
    else if(t==="pindai") jalanAlat("alat_pindai",[A.pindai,+A.batas],t);
    else if(t==="banding"){if(!A.asli||!A.ubah) return pesan("Pilih folder asli dan folder terjemahan");jalanAlat("alat_bandingkan",[A.asli,A.ubah,A.abaikan,A.salin],t)}};
  if(t==="hex"){
    $("aBuka").onclick=()=>{simpanIsianAlat();lihatHex()};
    $("aMaju").onclick=()=>{simpanIsianAlat();A.off=(+A.off||0)+512;lihatHex()};
    $("aMundur").onclick=()=>{simpanIsianAlat();A.off=Math.max(0,(+A.off||0)-512);lihatHex()};
    const cari=async mundur=>{simpanIsianAlat();if(!A.hex||!A.cari) return pesan("Pilih file dan isi kata yang dicari");
      const mulai=A.temu>=0?(mundur?A.temu:A.temu+1):(mundur?(+A.off||0):(+A.off||0));
      try{const r=await octLatar("alat_hex_cari",[A.hex,A.cari,A.cariMode,mulai,mundur]);if(r<0) return pesan("Tidak ditemukan lagi");A.temu=r;A.off=Math.max(0,r-r%16-64);$("aOff").value=A.off;lihatHex()}catch(e){pesan(e.message)}};
    $("aCariB").onclick=()=>cari(false);$("aCariS").onclick=()=>cari(true);
    if(A.hex) lihatHex();
  }
}
function simpanIsianAlat(){const v=id=>$(id)?$(id).value.trim():null;
  [["aP","periksa"],["aU","uji"],["aUN","ujiN"],["aUSeed","ujiSeed"],["aUNama","ujiNama"],["aUBatas","ujiBatas"],["aUMode","ujiMode"],["aG","pindai"],["aBatas","batas"],["aA","asli"],["aB","ubah"],["aAbai","abaikan"],["aS","salin"],["aCari","cari"],["aCMode","cariMode"]].forEach(([id,k])=>{const x=v(id);if(x!==null) A[k]=x});
  const h=v("aH");if(h!==null&&h!==A.hex){A.hex=h;A.temu=-1}
  const o=v("aOff");if(o!==null) A.off=/^0x/i.test(o)?parseInt(o,16)||0:(+o||0);
}
function lihatHex(){if(!A.hex){pesan("Pilih file dulu");return}
  let d;try{d=oct("alat_hex",[A.hex,A.off,512])}catch(e){pesan(e.message);return}
  A.off=d.offset;if($("aOff")) $("aOff").value=d.offset;
  const panjangCari=A.temu>=0?Math.max(1,A.cariMode==="hex"?A.cari.replace(/[^0-9a-f]/gi,"").length/2:A.cariMode==="utf16"?A.cari.length*2:new TextEncoder().encode(A.cari).length):0;
  const tanda=i=>A.temu>=0&&i>=A.temu&&i<A.temu+panjangCari;
  const rows=d.baris.map(([o,hx,asc])=>{const b=hx.split(" ");
    return o.toString(16).toUpperCase().padStart(8,"0")+"  "+b.map((x,k)=>tanda(o+k)?"<b>"+x+"</b>":x).join(" ")+" ".repeat(Math.max(0,47-hx.length))+"  "+asc.split("").map((c,k)=>tanda(o+k)?"<b>"+esc(c)+"</b>":esc(c)).join("")});
  $("aHexOut").innerHTML='<div class="mut kecil" style="margin-top:8px">Ukuran '+d.ukuran.toLocaleString("id-ID")+' byte · offset 0x'+d.offset.toString(16).toUpperCase()+(A.temu>=0?' · ditemukan di 0x'+A.temu.toString(16).toUpperCase():'')+'</div><div class="aHex">'+rows.join("\n")+'</div>';
}
function gbPilihan(){const g=S.gb;return g.mode==="oto"?g.data.otomatis:g.data.folder.filter(x=>g.pilih.has(x.folder)).map(x=>x.folder)}
function gbWz(){
  const g=S.gb,d=g.data,ada=d.dipindai>0;
  const st=[g.langkah===1?"on":"ok",ada?"ok":"",g.langkah===3?"on":ada?"ok":"",d.dibuat?"ok":""];
  $("gbWz").innerHTML=["Pilih","Pindai","Cek & edit","Buat"].map((n,i)=>'<button class="'+st[i]+'" data-wz="'+(i+1)+'"><span class="bul">'+(st[i]==="ok"?"✓":i+1)+'</span>'+n+'</button>').join('<span class="gr"></span>');
  $("gbWz").querySelectorAll("[data-wz]").forEach(b=>b.onclick=()=>{const k=+b.getAttribute("data-wz");
    if(k===1){g.langkah=1;rGbr()}
    else if(k===2){if(g.langkah===1) gbPindai();else{g.langkah=1;rGbr()}}
    else if(k===3){if(!ada){pesan("Pindai dulu (langkah 2)");return}g.langkah=3;g.daftar=null;rGbr()}
    else if(k===4){if(!ada){pesan("Pindai dan cek dulu");return}gbBuat()}});
}
function gbPilih(){
  const g=S.gb,d=g.data,fl=d.folder;
  let h='<div class="pilih" id="gbMode" style="margin-bottom:12px"><button data-v="oto"'+(g.mode==="oto"?' class="on"':'')+'>⚡ Otomatis</button><button data-v="pilih"'+(g.mode==="pilih"?' class="on"':'')+'>☑ Pilih sendiri</button></div>';
  if(d.bertulisan) h+='<button class="li utamaL" id="gbKeCek"><span class="ikon or">'+ik("edit")+'</span><span class="t"><b>Sudah ada hasil pindai</b><span>'+d.bertulisan+' gambar bertulisan. Lanjut cek &amp; edit tanpa memindai lagi.</span></span>'+ik("kanan")+'</button>';
  if(g.mode==="pilih"&&d.dipindai) h+='<div class="mut kecil" style="margin:0 2px 10px">Hasil folder yang sudah dipindai dan diedit tetap tersimpan. Di Cek &amp; edit hanya folder yang dipilih yang tampil; folder lain bisa dibuka lewat pilihan folder di sana.</div>';
  const baris=(x,i,cek)=>{
    return '<label class="gbF'+(cek&&x.folder.split(/\/|::/).length>2?' anak':'')+'">'+(cek?'<input type="checkbox" data-fi="'+i+'"'+(g.pilih.has(x.folder)?' checked':'')+'>':'')+
      '<span class="t"><b>'+esc(nmFolder(x.folder))+'</b><span>'+x.jumlah+' gambar'+(x.dipindai?' · '+x.dipindai+' sudah dipindai':'')+(x.bertulisan?' · '+x.bertulisan+' bertulisan':'')+'</span><br>'+
      (x.saran?'<span class="chip ok">disarankan</span>':'<span class="chip" style="background:var(--pn2);color:var(--mut)">biasanya tanpa tulisan</span>')+'</span>'+
      '<span class="th">'+x.contoh.map(r=>g.th[r]?'<img src="'+g.th[r]+'" alt="">':'<i class="sk" data-th="'+esc(r)+'"></i>').join("")+'</span></label>'};
  if(!fl.length) h+=kosongHtml("gambar","Tidak ada gambar","Tidak ditemukan gambar yang bisa dibaca di game ini.");
  else if(g.mode==="oto"){
    const sar=fl.filter(x=>x.saran);
    h+='<div class="pesan ok">Folder yang biasanya berisi tulisan (judul, menu, sistem, gambar cerita) dipilih otomatis.'+(sar.length?'':' <b>Tidak ada folder seperti itu di game ini</b>: pilih sendiri.')+'</div>';
    if(sar.length&&sar.every(x=>x.dipindai>=x.jumlah)&&fl.some(x=>x.dipindai<x.jumlah)) h+='<div class="pesan am">Semua folder yang disarankan sudah dipindai. Untuk memindai folder lain satu per satu, pilih <b>☑ Pilih sendiri</b> di atas.</div>';
    if(sar.length) h+='<div class="grupK">'+sar.map(x=>baris(x,fl.indexOf(x),false)).join("")+'</div>';
  }else{
    h+='<div class="baris" style="margin-bottom:8px"><button class="btn" id="gbSemua">Centang semua</button><button class="btn" id="gbSaran">Hanya yang disarankan</button></div>';
    h+='<div class="grupK">'+fl.map((x,i)=>baris(x,i,true)).join("")+'</div><div class="mut kecil" style="margin:6px 2px">Mencentang folder ikut mencentang subfoldernya. Folder di dalam arsip (RPA/RGSS) ditandai ›.</div>';
  }
  $("gbIsi").innerHTML=h;
  $("gbMode").querySelectorAll("button").forEach(b=>b.onclick=()=>{g.mode=b.getAttribute("data-v");const m=ls("gbMode",{});m[g.game]=g.mode;lsSet("gbMode",m);gbPilih()});
  if($("gbKeCek")) $("gbKeCek").onclick=()=>{g.langkah=3;g.daftar=null;g.lihat="semua";g.idx=0;rGbr()};
  const cb=[...$("gbIsi").querySelectorAll("[data-fi]")];
  cb.forEach(c=>c.onchange=()=>{const f=fl[+c.getAttribute("data-fi")].folder,on=c.checked;
    fl.forEach(x=>{if(x.folder===f||(f&&(x.folder.startsWith(f+"/")||x.folder.startsWith(f+"::")))){if(on) g.pilih.add(x.folder);else g.pilih.delete(x.folder)}});
    cb.forEach(k=>k.checked=g.pilih.has(fl[+k.getAttribute("data-fi")].folder));gbHitung()});
  if($("gbSemua")) $("gbSemua").onclick=()=>{const semua=fl.every(x=>g.pilih.has(x.folder));fl.forEach(x=>semua?g.pilih.delete(x.folder):g.pilih.add(x.folder));gbPilih()};
  if($("gbSaran")) $("gbSaran").onclick=()=>{g.pilih=new Set(d.otomatis);gbPilih()};
  gbHitung();gbThumb();
}
function gbHitung(){
  const g=S.gb,fl=g.data.folder,pil=gbPilihan(),x=fl.filter(f=>pil.includes(f.folder));
  const n=x.reduce((a,f)=>a+f.jumlah,0),perlu=x.reduce((a,f)=>a+f.jumlah-f.dipindai,0);
  $("gbBawah").innerHTML='<div class="mut kecil" style="flex:1 1 100%;margin-bottom:6px">'+x.length+' folder · '+n+' gambar'+(n?' ≈ '+perlu+' permintaan Gemini'+(perlu<n?' ('+(n-perlu)+' sudah dipindai)':''):'')+'</div>'+
    (n&&!perlu?'<button class="btn" id="gbUlangP">↻ Pindai ulang</button><button class="btn p" id="gbLanjut">Cek &amp; edit →</button>':'<button class="btn p" id="gbMulai"'+(n?'':' disabled')+'>Pindai tulisan →</button>');
  if($("gbMulai")) $("gbMulai").onclick=()=>gbPindai();
  if($("gbUlangP")) $("gbUlangP").onclick=()=>gbPindaiUlangFolder(pil);
  if($("gbLanjut")) $("gbLanjut").onclick=()=>{try{oct("gbr_pilih",[g.game,pil])}catch(e){}g.langkah=3;g.daftar=null;g.lihat=null;g.idx=0;rGbr()};
}
async function gbThumb(){
  const g=S.gb,tok=g.tok;
  for(const e of [...$("gbIsi").querySelectorAll("[data-th]")]){
    if(tok!==g.tok||layarAktif()!=="sGbr") return;
    const r=e.getAttribute("data-th");
    if(g.th[r]===undefined){try{g.th[r]=await octLatar("gbr_kecil",[g.game,r,96])}catch(x){g.th[r]=""}}
    if(g.th[r]){const im=document.createElement("img");im.src=g.th[r];e.replaceWith(im)}else e.classList.remove("sk");
  }
}
async function gbPindai(files,ulang){
  const g=S.gb;
  if(!files){const pil=gbPilihan();if(!pil.length){pesan("Pilih minimal satu folder");return}try{oct("gbr_pilih",[g.game,pil])}catch(e){}
    if(!(S.info&&S.info.ada_key)&&!await tanya("Belum ada API key AI. Pindai tulisan memakai Gemini (gratis), jadi isi key di Pengaturan dulu agar pindaian berhasil.",{ok:"Tetap lanjut"})) return;
    g.langkah=3;g.data=null;g.daftar=null;g.lihat=null;g.idx=0;jalankan("gambar_pindai",[g.game,pil,false,null],"Pindai tulisan di gambar");return}
  g.daftar=null;g.data=null;jalankan("gambar_pindai",[g.game,null,!!ulang,files],"Pindai ulang gambar");
}
/** Daftar gambar yang dianggap tanpa tulisan atau gagal dibaca, dengan model yang memindainya: bisa dipindai ulang. */
function gbLihatTanpa(d){
  const g=S.gb,T=d.tanpa||[];
  const ket=t=>t.status==="gagal"?"Gagal dibaca"+(t.galat?": "+t.galat:""):"Tanpa tulisan menurut "+((t.dicoba||[]).length>1?t.dicoba.join(", "):(t.model||"AI"))+(t.lemah?" (model ringan, dipindai lagi otomatis)":"");
  lembar("Tanpa tulisan atau gagal",'<div class="mut kecil" style="margin-bottom:8px">Pindai ulang memakai model Gemini kuat yang <b>belum</b> mencoba gambar itu, dengan perintah memeriksa lebih teliti. Hasil yang sudah bertulisan tidak akan hilang.</div><div class="grupK">'+
    T.map((t,i)=>'<div class="gbF"><span class="t"><b style="overflow-wrap:anywhere">'+esc(t.rel.split("/").pop().split("::").pop())+'</b><span>'+esc(ket(t))+'</span></span>'+
      '<span class="th">'+(g.th[t.rel]?'<img src="'+g.th[t.rel]+'" alt="">':'<i class="sk" data-tht="'+i+'"></i>')+'</span><button class="btn kecil" data-tpu="'+i+'" style="flex:none;min-width:0;padding:6px 10px">↻ Pindai ulang</button></div>').join("")+'</div>'+
    '<button class="btn p lebar" id="gbTanpaS" style="margin-top:10px">↻ Pindai ulang semua ('+T.length+')</button>',root=>{
      root.querySelectorAll("[data-tpu]").forEach(b=>b.onclick=()=>{tutupLembar();gbPindai([T[+b.getAttribute("data-tpu")].rel],true)});
      $("gbTanpaS").onclick=()=>{tutupLembar();gbPindai(T.map(t=>t.rel),true)};
      root.querySelectorAll("[data-tht]").forEach(async e=>{const r=T[+e.getAttribute("data-tht")].rel;
        if(g.th[r]===undefined){try{g.th[r]=await octLatar("gbr_kecil",[g.game,r,96])}catch(x){g.th[r]=""}}
        if(g.th[r]){const im=document.createElement("img");im.src=g.th[r];e.replaceWith(im)}else e.classList.remove("sk")});
    });
}
/** Pindai ulang semua gambar di folder terpilih (hasil edit folder itu diganti hasil baru, folder lain tidak). */
async function gbPindaiUlangFolder(folders){
  const g=S.gb;folders=(folders||[]).filter(f=>f!=null);if(!folders.length){pesan("Pilih minimal satu folder");return}
  const nm=folders.length===1?nmFolder(folders[0]):folders.length+" folder";
  if(!await tanya("Pindai ulang semua gambar di "+nm+"?\n\nTerjemahan, warna, dan ukuran huruf yang sudah kamu ubah di folder ini diganti hasil pindai baru. Folder lain tidak berubah. Setiap gambar memakai satu permintaan Gemini.",{ok:"Pindai ulang"})) return;
  try{oct("gbr_pilih",[g.game,folders])}catch(e){}
  g.langkah=3;g.data=null;g.daftar=null;g.lihat=null;g.idx=0;jalankan("gambar_pindai",[g.game,folders,true,null],"Pindai ulang folder gambar");
}
function gbBuat(){const g=S.gb;g.daftar=null;g.data=null;jalankan("gambar_buat",g.game,"Buat gambar terjemahan")}
async function gbCek(tok){
  const g=S.gb;
  if(!g.daftar){$("gbIsi").innerHTML='<div class="skLi sk" style="height:220px"></div><div class="skLi sk"></div>';$("gbBawah").innerHTML="";
    try{g.daftar=await octLatar("gbr_daftar",[g.game,g.lihat||null])}catch(e){$("gbIsi").innerHTML='<div class="pesan wr">'+esc(e.message)+'</div>';return}
    if(tok!==g.tok) return}
  const d=g.daftar,L=d.gambar;
  if(g.kelola){gbKelola();return}
  const nHapus=(d.dihapus||[]).length;
  const info=(d.kosong?d.kosong+' gambar tanpa tulisan':'')+(d.gagal?(d.kosong?' · ':'')+d.gagal+' gagal dipindai':'')+
    (nHapus?((d.kosong||d.gagal)?' · ':'')+nHapus+' gambar dihapus dari daftar (tidak dibuat dan tidak dipasang saat Inject)':'');
  if(!L.length&&nHapus){
    $("gbIsi").innerHTML=kosongHtml("gambar","Semua gambar dihapus dari daftar",info+".",'<button class="btn p" id="gbKel0">Kelola daftar</button>');
    $("gbKel0").onclick=()=>{g.kelola=true;gbCek(g.tok)};$("gbBawah").innerHTML="";return}
  if(!L.length&&d.tampil&&(d.per_folder||[]).length){
    $("gbIsi").innerHTML=gbPilihFolder(d)+kosongHtml("gambar","Folder ini belum punya gambar bertulisan",(info?info+". ":"")+"Pilih folder lain di atas, atau pindai folder ini dulu.",'<button class="btn p" id="gbKe1">Pilih folder</button>');
    $("gbKe1").onclick=()=>{g.langkah=1;rGbr()};pasangPilihFolder();$("gbBawah").innerHTML="";return}
  if(!L.length){
    $("gbIsi").innerHTML=kosongHtml("gambar","Belum ada tulisan ditemukan",(info?info+". ":"")+"Pilih folder lain atau pindai dulu.",'<button class="btn p" id="gbKe1">Pilih folder</button>'+((d.tanpa||[]).length?'<button class="btn" id="gbTanpa0" style="margin-top:8px">Lihat '+d.tanpa.length+' gambar tanpa tulisan</button>':''));
    $("gbKe1").onclick=()=>{g.langkah=1;rGbr()};if($("gbTanpa0")) $("gbTanpa0").onclick=()=>gbLihatTanpa(d);$("gbBawah").innerHTML="";return}
  g.idx=Math.max(0,Math.min(g.idx||0,L.length-1));const x=L[g.idx],nm=x.rel.split("/").pop().split("::").pop();
  let h=gbPilihFolder(d);
  h+='<div class="gbNav"><button class="ib" id="gbPrev" title="Gambar sebelumnya" aria-label="Gambar sebelumnya"'+(g.idx?'':' disabled')+'>'+ik("kiri")+'</button><select id="gbLoncat">'+L.map((y,i)=>'<option value="'+i+'"'+(i===g.idx?' selected':'')+'>'+(i+1)+'/'+L.length+' · '+esc(y.rel.split("/").pop().split("::").pop())+(y.lewati?' (dilewati)':y.dibuat?' ✓':'')+'</option>').join("")+'</select><button class="ib" id="gbNext" title="Gambar berikutnya" aria-label="Gambar berikutnya"'+(g.idx<L.length-1?'':' disabled')+'>'+ik("kanan")+'</button></div>';
  h+='<div class="kartu"><b style="overflow-wrap:anywhere">'+esc(nm)+'</b> '+(x.lewati?'<span class="chip am">dilewati</span>':x.dibuat?'<span class="chip ok">sudah dibuat</span>':'')+'<div class="mut kecil" style="overflow-wrap:anywhere">'+esc(nmFolder(x.folder))+(x.ukuran?' · '+x.ukuran[0]+'×'+x.ukuran[1]:'')+'</div>'+
    '<div class="gbDua"><figure>'+(g.asli[x.rel]?'<img src="'+g.asli[x.rel]+'" alt="">':'<div class="kos sk" id="gbA"></div>')+'<figcaption>Asli</figcaption></figure><figure><div class="kos sk" id="gbH"></div><figcaption>Pratinjau</figcaption></figure></div>'+
    '<div class="mut kecil" style="text-align:center">Gambar '+(g.idx+1)+' dari '+L.length+' · geser untuk pindah</div>';
  x.blok.forEach((b,i)=>{
    const arah=b.arah||"mendatar";
    h+='<div class="gbB'+(b.aktif?'':' mati')+'"><div class="o">'+(i+1)+'. '+esc(b.teks||"(tulisan)")+(b.asli_menurun?' <span class="chip am">asli menurun</span>':'')+'</div>'+
      '<textarea class="isian" rows="2" data-tl="'+i+'" placeholder="Terjemahan"'+(b.aktif?'':' disabled')+'>'+esc(b.terjemahan)+'</textarea>'+
      '<div class="pilih" data-arah="'+i+'">'+ARAH_NM.map(([k,n])=>'<button data-v="'+k+'"'+(k===arah?' class="on"':'')+(b.aktif?'':' disabled')+'>'+n+'</button>').join("")+'</div>'+
      (b.aktif?gbGaya(b,i):'')+
      '<div class="baris" style="align-items:center;margin-top:4px"><label class="sakelar" style="flex:1;margin:6px 0 0"><input type="checkbox" data-akt="'+i+'"'+(b.aktif?' checked':'')+'><span>'+(b.aktif?'Diterjemahkan':'Dibiarkan asli')+'</span></label>'+
      (b.tl_ai&&b.tl_ai!==b.terjemahan?'<button class="btn kecil" data-rst="'+i+'" style="flex:none;min-width:0;padding:6px 10px">↺ Hasil AI</button>':'')+'</div>'+
      '<div class="baris" style="margin-top:6px">'+(i<x.blok.length-1?'<button class="btn kecil" data-gab="'+i+'" style="flex:none;min-width:0;padding:6px 10px">⤓ Gabung dengan '+(i+2)+'</button>':'')+
      (b.asal?'<button class="btn kecil" data-pis="'+i+'" style="flex:none;min-width:0;padding:6px 10px">⤒ Pisahkan lagi</button>':'')+'</div></div>'});
  h+='<div class="baris" style="margin-top:12px"><button class="btn" id="gbUlang">↻ Pindai ulang gambar ini</button><button class="btn" id="gbUlangF">↻ Pindai ulang folder</button></div><div class="baris" style="margin-top:8px"><button class="btn" id="gbLewati">'+(x.lewati?'Pakai gambar ini':'Lewati gambar')+'</button></div>'+
    '<div class="baris" style="margin-top:8px"><button class="btn" id="gbHapus">✕ Hapus dari daftar</button><button class="btn" id="gbKelola">☰ Kelola daftar ('+L.length+(nHapus?' + '+nHapus+' dihapus':'')+')</button></div></div>';
  if((d.tanpa||[]).length) h+='<button class="li" id="gbTanpa"><span class="ikon or">'+ik("info")+'</span><span class="t"><b>'+d.tanpa.length+' gambar tanpa tulisan atau gagal</b><span>Lihat model yang memindainya, lalu pindai ulang yang sebenarnya bertulisan.</span></span>'+ik("kanan")+'</button>';
  h+='<div class="mut kecil" style="margin:2px 2px 10px">Mendatar = tulisan biasa. <b>Diputar</b> = tulisan mendatar diputar 90° (dibaca dari atas), cocok untuk kotak sempit tinggi. <b>Menurun</b> = huruf ditumpuk ke bawah seperti tulisan Jepang.'+(info?'<br>'+info+'.':'')+'</div>';
  $("gbIsi").innerHTML=h;
  const siap=L.filter(y=>y.siap&&!y.dibuat).length,total=L.filter(y=>y.siap).length;
  $("gbBawah").innerHTML='<button class="btn" id="gbKe1b">Pilih folder</button><button class="btn p" id="gbBuat"'+(total?'':' disabled')+'>Buat '+(siap||total)+' gambar</button>';
  $("gbKe1b").onclick=()=>{g.langkah=1;rGbr()};$("gbBuat").onclick=gbBuat;pasangPilihFolder();
  const pindah=k=>{if(k<0||k>=L.length) return;g.idx=k;gbCek(g.tok);window.scrollTo(0,0)};
  $("gbPrev").onclick=()=>pindah(g.idx-1);$("gbNext").onclick=()=>pindah(g.idx+1);$("gbLoncat").onchange=e=>pindah(+e.target.value);
  $("gbUlang").onclick=()=>gbPindai([x.rel],true);
  $("gbUlangF").onclick=()=>gbPindaiUlangFolder(d.tampil&&d.tampil.length?d.tampil:[x.folder]);
  const ubah=(i,o,ulangRender)=>{let r;try{r=oct("gbr_ubah",[g.game,x.rel,i,o])}catch(e){pesan(e.message);return}
    x.blok=r.blok;x.lewati=r.lewati;x.dibuat=false;x.siap=!x.lewati&&x.blok.some(b=>b.aktif&&b.terjemahan);
    if(ulangRender) gbCek(g.tok); else gbPrev(x);};
  $("gbLewati").onclick=()=>ubah(null,{lewati:!x.lewati},true);
  $("gbHapus").onclick=()=>{let r;try{r=oct("gbr_hapus",[g.game,[x.rel],true])}catch(e){pesan(e.message);return}
    L.splice(g.idx,1);d.dihapus=r.dihapus;g.data=null;pesan("Dihapus dari daftar: tidak dibuat dan tidak dipasang saat Inject");gbCek(g.tok)};
  $("gbKelola").onclick=()=>{g.kelola=true;gbCek(g.tok)};
  if($("gbTanpa")) $("gbTanpa").onclick=()=>gbLihatTanpa(d);
  $("gbIsi").querySelectorAll("[data-tl]").forEach(t=>t.oninput=()=>{clearTimeout(g.tT);const i=+t.getAttribute("data-tl");g.tT=setTimeout(()=>ubah(i,{terjemahan:t.value}),700)});
  $("gbIsi").querySelectorAll("[data-arah] button").forEach(b=>b.onclick=()=>{const i=+b.parentNode.getAttribute("data-arah");ubah(i,{arah:b.getAttribute("data-v")},true)});
  $("gbIsi").querySelectorAll("[data-akt]").forEach(c=>c.onchange=()=>ubah(+c.getAttribute("data-akt"),{aktif:c.checked},true));
  $("gbIsi").querySelectorAll("[data-wh]").forEach(b=>b.onclick=()=>ubah(+b.getAttribute("data-wh"),{warna:b.getAttribute("data-c")},true));
  $("gbIsi").querySelectorAll("[data-lt]").forEach(b=>b.onclick=()=>ubah(+b.getAttribute("data-lt"),{latar:b.getAttribute("data-c")},true));
  const hex=(el,kunci)=>el.onchange=()=>{const v=el.value.trim();if(v&&!/^#?[0-9a-f]{6}$/i.test(v)){pesan("Tulis kode warna seperti #ffcc00");return}
    ubah(+el.getAttribute(kunci==="warna"?"data-whx":"data-ltx"),{[kunci]:v&&!v.startsWith("#")?"#"+v:v},true)};
  $("gbIsi").querySelectorAll("[data-whx]").forEach(el=>hex(el,"warna"));
  $("gbIsi").querySelectorAll("[data-ltx]").forEach(el=>hex(el,"latar"));
  $("gbIsi").querySelectorAll("[data-brs]").forEach(b=>b.onclick=()=>ubah(+b.getAttribute("data-brs"),{baris:b.getAttribute("data-v")},true));
  $("gbIsi").querySelectorAll("[data-uk]").forEach(b=>b.onclick=()=>{const i=+b.getAttribute("data-uk"),dd=+b.getAttribute("data-d"),sk=x.blok[i].skala||100;
    ubah(i,{skala:dd?Math.max(50,Math.min(200,sk+dd)):100},true)});
  const gabPis=(fn,i)=>{let r;try{r=oct(fn,[g.game,x.rel,i])}catch(e){pesan(e.message);return}
    x.blok=r.blok;x.dibuat=false;x.siap=!x.lewati&&x.blok.some(b=>b.aktif&&b.terjemahan);gbCek(g.tok)};
  $("gbIsi").querySelectorAll("[data-gab]").forEach(b=>b.onclick=()=>gabPis("gbr_gabung",+b.getAttribute("data-gab")));
  $("gbIsi").querySelectorAll("[data-pis]").forEach(b=>b.onclick=()=>gabPis("gbr_pisah",+b.getAttribute("data-pis")));
  $("gbIsi").querySelectorAll("[data-rst]").forEach(b=>b.onclick=()=>{const i=+b.getAttribute("data-rst");try{const r=oct("gbr_reset",[g.game,x.rel,i]);x.blok=r.blok}catch(e){pesan(e.message)}gbCek(g.tok)});
  // geser kiri/kanan untuk pindah gambar
  const isi=$("gbIsi");let x0=null,y0=null;
  isi.ontouchstart=ev=>{if(ev.target.closest("textarea,select,input,.pilih")){x0=null;return}x0=ev.touches[0].clientX;y0=ev.touches[0].clientY};
  isi.ontouchend=ev=>{if(x0==null) return;const dx=ev.changedTouches[0].clientX-x0,dy=ev.changedTouches[0].clientY-y0;x0=null;if(Math.abs(dx)>70&&Math.abs(dx)>Math.abs(dy)*1.5) pindah(g.idx+(dx<0?1:-1))};
  if(!g.asli[x.rel]) octLatar("gbr_kecil",[g.game,x.rel,720]).then(u=>{g.asli[x.rel]=u;const a=$("gbA");if(a&&L[g.idx]===x){const im=document.createElement("img");im.src=u;a.replaceWith(im)}}).catch(()=>{});
  gbPrev(x);
}
/** Pilihan folder di Cek & edit: folder yang dipilih terakhir tampil sendiri, folder lain tetap bisa dibuka. */
function gbPilihFolder(d){
  const pf=d.per_folder||[];if(pf.length<2&&!d.tampil) return "";
  const kini=d.tampil&&d.tampil.length===1?d.tampil[0]:(d.tampil?null:"semua");
  return '<div class="baris" style="align-items:center;margin-bottom:10px"><span class="mut kecil" style="flex:none">Folder</span><select id="gbFolder" style="flex:1;min-width:0">'+
    (d.tampil&&d.tampil.length>1?'<option value="" selected>'+d.tampil.length+' folder terpilih</option>':'')+
    pf.map(f=>'<option value="f:'+esc(f.folder)+'"'+(kini!=="semua"&&f.folder===kini?' selected':'')+'>'+esc(nmFolder(f.folder))+' · '+f.jumlah+' gambar'+(f.dibuat?', '+f.dibuat+' dibuat':'')+'</option>').join("")+
    '<option value="semua"'+(kini==="semua"?' selected':'')+'>Semua folder</option></select></div>';
}
function pasangPilihFolder(){
  const e=$("gbFolder"),g=S.gb;if(!e) return;
  e.onchange=()=>{const v=e.value;if(!v) return;g.lihat=v==="semua"?"semua":[v.slice(2)];g.idx=0;g.daftar=null;gbCek(g.tok)};
}
function gbGaya(b,i){
  const w=(b.warna||"").toLowerCase(),l=(b.latar||"").toLowerCase(),sk=b.skala||100;
  const sw=(attr,c,on)=>'<button class="gbSw'+(on?' on':'')+'" data-'+attr+'="'+i+'" data-c="'+c+'" title="'+c+'" aria-label="'+c+'" style="background:'+c+'"></button>';
  return '<div class="gbGaya"><div class="gbBar"><span class="mut kecil">Warna huruf</span>'+GB_WARNA.map(c=>sw("wh",c,c===w)).join("")+
      '<input class="isian gbHex" data-whx="'+i+'" maxlength="7" placeholder="#rrggbb" value="'+esc(w)+'" aria-label="Kode warna huruf">'+
      (b.warna_ai&&w!==String(b.warna_ai).toLowerCase()?'<button class="btn kecil" data-wh="'+i+'" data-c="">↺ Asli</button>':'')+'</div>'+
    '<div class="gbBar"><span class="mut kecil">Latar</span><button class="btn kecil'+(l?'':' on')+'" data-lt="'+i+'" data-c="">Otomatis</button>'+GB_WARNA.map(c=>sw("lt",c,c===l)).join("")+
      '<input class="isian gbHex" data-ltx="'+i+'" maxlength="7" placeholder="#rrggbb" value="'+esc(l)+'" aria-label="Kode warna latar"></div>'+
    '<div class="gbBar"><span class="mut kecil">Ukuran huruf</span><button class="btn kecil" data-uk="'+i+'" data-d="-10"'+(sk<=50?' disabled':'')+'>A−</button>'+
      '<b style="min-width:52px;text-align:center">'+(sk===100?'Otomatis':sk+'%')+'</b><button class="btn kecil" data-uk="'+i+'" data-d="10"'+(sk>=200?' disabled':'')+'>A+</button>'+
      (sk!==100?'<button class="btn kecil" data-uk="'+i+'" data-d="0">Otomatis</button>':'')+'</div>'+
    ((b.arah||"mendatar")!=="menurun"?'<div class="gbBar"><span class="mut kecil">Baris</span>'+[["otomatis","Otomatis"],["satu","Satu baris"],["bungkus","Pindah baris"]].map(([k,n])=>'<button class="btn kecil'+((b.baris||"otomatis")===k?' on':'')+'" data-brs="'+i+'" data-v="'+k+'">'+n+'</button>').join("")+'</div>':'')+'</div>';
}
function gbKelola(){
  // semua gambar bertulisan + yang sudah dihapus; centang = ikut diterjemahkan & dipasang
  const g=S.gb,d=g.daftar,hapus=new Set(d.dihapus||[]);
  const semua=[...d.gambar.map(y=>y.rel),...(d.dihapus||[])].sort();
  if(!g.kelPilih) g.kelPilih=new Set(semua.filter(r=>!hapus.has(r)));
  const P_=g.kelPilih;
  let h='<div class="pesan ok">Centang gambar yang ingin diterjemahkan. Gambar yang tidak dicentang dihapus dari daftar: tidak dipindai, tidak dibuat, dan saat Inject game memakai gambar aslinya.</div>'+
    '<div class="baris" style="margin-bottom:8px"><button class="btn" id="gbKSemua">Centang semua</button><button class="btn" id="gbKKosong">Kosongkan</button></div><div class="grupK">';
  semua.forEach((r,i)=>{h+='<label class="gbF"><input type="checkbox" data-ki="'+i+'"'+(P_.has(r)?' checked':'')+'><span class="t"><b style="overflow-wrap:anywhere">'+esc(r.split("/").pop().split("::").pop())+'</b><span>'+esc(nmFolder(r.includes("/")?r.slice(0,r.lastIndexOf("/")):""))+(hapus.has(r)?' · dihapus':'')+'</span></span>'+
    '<span class="th">'+(g.th[r]?'<img src="'+g.th[r]+'" alt="">':'<i class="sk" data-th="'+esc(r)+'"></i>')+'</span></label>'});
  h+='</div>';
  $("gbIsi").innerHTML=h;
  const hitung=()=>{$("gbBawah").innerHTML='<div class="mut kecil" style="flex:1 1 100%;margin-bottom:6px">'+P_.size+' dari '+semua.length+' gambar dipakai · '+(semua.length-P_.size)+' dihapus dari daftar</div>'+
      '<button class="btn" id="gbKBatal">Batal</button><button class="btn p" id="gbKSimpan">Simpan</button>';
    $("gbKBatal").onclick=()=>{g.kelola=false;g.kelPilih=null;gbCek(g.tok)};
    $("gbKSimpan").onclick=()=>{const keluar=semua.filter(r=>!P_.has(r)&&!hapus.has(r)),masuk=semua.filter(r=>P_.has(r)&&hapus.has(r));
      try{if(keluar.length) oct("gbr_hapus",[g.game,keluar,true]);if(masuk.length) oct("gbr_hapus",[g.game,masuk,false])}catch(e){pesan(e.message);return}
      g.kelola=false;g.kelPilih=null;g.daftar=null;g.data=null;g.idx=0;
      pesan(keluar.length||masuk.length?(keluar.length?keluar.length+' gambar dihapus dari daftar':'')+(keluar.length&&masuk.length?', ':'')+(masuk.length?masuk.length+' dikembalikan':''):'Tidak ada perubahan');gbCek(g.tok)}};
  $("gbIsi").querySelectorAll("[data-ki]").forEach(c=>c.onchange=()=>{const r=semua[+c.getAttribute("data-ki")];if(c.checked) P_.add(r);else P_.delete(r);hitung()});
  $("gbKSemua").onclick=()=>{semua.forEach(r=>P_.add(r));gbKelola()};
  $("gbKKosong").onclick=()=>{P_.clear();gbKelola()};
  hitung();gbThumb();
}
function gbPrev(x){
  const g=S.gb,n=g.prevN=(g.prevN||0)+1;
  octLatar("gbr_pratinjau",[g.game,x.rel,720]).then(p=>{if(n!==g.prevN) return;const h=$("gbH");if(!h) return;
    if(h.tagName==="IMG") h.src=p.hasil;else{const im=document.createElement("img");im.id="gbH";im.src=p.hasil;h.replaceWith(im)}}).catch(e=>{const h=$("gbH");if(h) h.classList.remove("sk")});
}
/** Panel rincian Asisten perbaikan (dibuka dari ikon mengambang / Pengaturan). Data: AS.d dari asisten_daftar. */
function asPanel(){
  const d=AS.d||{},ks=(d.kartu||[]).slice().sort((a,b)=>(b.waktu||0)-(a.waktu||0)),baru=AS.baruPanel||[];
  const LAMPU={ok:["cek","ok"],sebagian:["info","am"],gagal:["info","wr"],belum:["more",""]},ST={perlu:["Perlu keputusanmu","mr"],diperbaiki:["Sudah diperbaiki","hj"],info:["Catatan",""]};
  const lalu=t=>{if(!t) return "";const s=Math.max(0,Date.now()/1000-t);
    return s<60?"baru saja":s<3600?Math.floor(s/60)+" mnt lalu":s<86400?Math.floor(s/3600)+" jam lalu":new Date(t*1000).toLocaleDateString("id-ID",{day:"numeric",month:"short"})};
  const jalan=d.jalan?'<div class="pesan" style="margin-bottom:8px">Asisten sedang mencoba perbaikan aman…</div>':'';
  // kartu yang diminta, atau masalah terbaru, langsung terbuka; yang lain satu baris (ketuk untuk membuka)
  const lama=new Set([...$("lIsi").querySelectorAll("details.asK[open]")].map(e=>e.dataset.id)),ulang=AS.panel&&!!$("lIsi").querySelector("details.asK");
  const awal=AS.fokus||(ks.find(k=>k.status==="perlu")||ks[0]||{}).id;
  const kartu=(k,i)=>{const st=ST[k.status]||ST.info;
    const tahap=(k.tahap||[]).map(t=>{const l=LAMPU[t.status]||LAMPU.belum;return '<div class="asT '+esc(t.status||"belum")+'"><span class="l '+l[1]+'">'+ik(l[0],18)+'</span><span><b>'+esc(t.nama)+'</b>'+(t.ket?'<span class="k">'+esc(t.ket)+'</span>':'')+'</span></div>'}).join("");
    const temuan=(k.temuan||[]).length?'<div class="asSub">Yang ditemukan</div><ul class="asTm">'+k.temuan.map(x=>'<li>'+esc(x)+'</li>').join("")+'</ul>':'';
    const saran=(k.saran||[]).length?'<div class="asSub">Yang bisa dilakukan</div>'+k.saran.map((x,j)=>'<button class="btn asS'+(j?'':' p')+'" data-as="coba" data-k="'+i+'" data-i="'+j+'"><b>'+(x.aksi?'Jalankan: ':'Coba: ')+esc(x.judul)+'</b>'+(x.ket?'<span class="kecil">'+esc(x.ket)+'</span>':'')+'</button>').join(""):'';
    const rinci=(k.rinci||[]).length?'<div class="asSub">Catatan proses</div><div class="asLg">'+k.rinci.map(x=>'<div>'+esc(x)+'</div>').join("")+'</div>':'';
    const resep=(k.resep_aktif||[]).length?'<div class="pesan ok" style="margin-top:8px">Dipakai untuk game ini: '+k.resep_aktif.map(x=>esc(x.judul)).join(", ")+
      '<div><button class="btn" data-as="batal" data-k="'+i+'" style="margin-top:6px">Kembali ke cara bawaan</button></div></div>':'';
    return '<details class="kartu asK '+esc(k.status||"info")+'" data-id="'+esc(k.id)+'"'+((ulang?lama.has(k.id):k.id===awal)?' open':'')+'>'+
      '<summary><span class="ikon '+st[1]+'">'+ik(k.status==="diperbaiki"?"cek":"asisten")+'</span><span class="t"><b>'+esc(k.judul||st[0])+'</b><span class="k">'+esc(k.game||"Game")+' · '+(k.proses==="inject"?"Masukkan ke game":"Ambil teks")+' · '+lalu(k.waktu)+(baru.indexOf(k.id)>=0?' · baru':'')+'</span></span>'+ik("kanan",20)+'</summary>'+
      (k.ringkas?'<p class="kecil">'+esc(k.ringkas)+'</p>':'')+
      (k.profil?'<p class="mut kecil">Cara penulisan game: '+esc(k.profil)+'</p>':'')+
      (tahap?'<div class="asTh">'+tahap+'</div>':'')+temuan+saran+rinci+resep+
      '<div class="baris">'+(k.lanjut?'<button class="btn" data-as="lanjut" data-k="'+i+'">Lanjut dari tahap ini</button>':'')+
        '<button class="btn" data-as="salin" data-k="'+i+'">Salin rincian</button>'+
        '<button class="btn" data-as="lapor" data-k="'+i+'">Laporkan kendala</button>'+
        '<button class="btn" data-as="hapus" data-k="'+i+'" aria-label="Hapus catatan ini">Hapus</button></div></details>'};
  const pil=(kunci,nilai,xs)=>'<div class="pilih" data-aso="'+kunci+'">'+xs.map(([v,n])=>'<button data-v="'+v+'"'+(nilai===v?' class="on"':'')+'>'+n+'</button>').join("")+'</div>';
  const isi=jalan+(ks.length?ks.map(kartu).join(""):
    '<div class="kosong2"><div class="ilus"><div class="bulat"></div><span class="ikon">'+ik("asisten")+'</span></div><b>Belum ada catatan</b><p>Asisten bekerja otomatis untuk semua engine saat Ambil teks dan Masukkan ke game.</p></div>')+
    '<div class="kartu"><b>Cara kerja asisten</b>'+pil("asisten_mode",d.mode,[["otomatis","Perbaiki sendiri"],["beritahu","Hanya beri tahu"],["mati","Mati"]])+
      '<b style="display:block;margin-top:12px">Ikon mengambang</b>'+pil("asisten_ikon",d.ikon,[["selalu","Selalu"],["catatan","Saat ada catatan"],["mati","Mati"]])+'</div>';
  const rincianTeks=k=>{const gagal=(k.tahap||[]).filter(t=>t.status==="gagal"||t.status==="sebagian").map(t=>"- "+t.nama+(t.ket?": "+t.ket:""));
    return ["Asisten perbaikan: "+(k.judul||""),k.ringkas||"",gagal.length?"Tahap bermasalah:\n"+gagal.join("\n"):"",
      (k.temuan||[]).length?"Temuan:\n"+k.temuan.map(x=>"- "+x).join("\n"):"",(k.rinci||[]).length?"Catatan proses:\n"+k.rinci.map(x=>"- "+x).join("\n"):""].filter(Boolean).join("\n\n")};
  const y=ulang?$("lembar").scrollTop:0;
  lembar("Asisten perbaikan",isi,el=>{
    if(y) $("lembar").scrollTop=y;
    el.querySelectorAll("[data-aso] button").forEach(b=>b.onclick=()=>{const g=b.parentNode.dataset.aso;
      try{muatOpsiLanjut(oct("atur_opsi_lanjut",[{[g]:b.dataset.v}]))}catch(e){pesan(e.message);return}
      b.parentNode.querySelectorAll("button").forEach(q=>q.classList.toggle("on",q===b))});
    el.querySelectorAll("[data-as]").forEach(b=>b.onclick=async()=>{
      const a=b.dataset.as,k=ks[+b.dataset.k];
      if(!k) return;
      if(a==="coba"){const x=(k.saran||[])[+b.dataset.i];if(!x) return;tutupLembar();jalankan("asisten_resep",[k.folder,x.kode],"Asisten: "+x.judul);return}
      if(a==="lanjut"){const l=k.lanjut;tutupLembar();jalankan(l.jenis,l.arg,l.judul);return}
      if(a==="salin"){if(OCT.salin) OCT.salin(rincianTeks(k));pesan("Rincian disalin");return}
      if(a==="lapor"){const teks=rincianTeks(k);
        tutupLembar();bukaLapor({folder:k.folder,teks});return}
      if(a==="hapus"){b.disabled=true;octLatar("asisten_hapus",[k.id]).then(asTerapkan).catch(e=>{b.disabled=false;pesan(e.message)});return}
      if(a==="batal"){
        if(!await tanya("Kembalikan "+(k.game||"game ini")+" ke cara bawaan?\n\nPerbaikan dari asisten tidak dipakai lagi mulai Ambil teks berikutnya.",{ok:"Kembalikan"})) return;
        octLatar("asisten_resep_batal",[k.folder]).then(d2=>{asTerapkan(d2);pesan("Cara bawaan dipakai lagi")}).catch(e=>pesan(e.message))}
    })});
  AS.panel=true;
}
({asPanel,bukaOpsiEkstrak,bukaPlugin,bukaTataPad,cekTata,gbBuat,gbCek,gbGaya,gbHitung,gbKelola,gbLihatTanpa,gbPilih,gbPilihFolder,gbPilihan,gbPindai,gbPindaiUlangFolder,gbPrev,gbThumb,gbWz,hasilHtml,jalanAlat,jalurHtml,laporanUji,lihatHex,muatTataPad,pasangPilihFolder,periksaPorting,pilihJalur,profilTokoh,rAlat,rIstilah,simpanIsianAlat,tampilMutu})
