# Bagian dari penerjemah.py (bahasa_baris). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# BAHASA PER BARIS: apakah satu baris berbahasa asal yang dipilih pengguna. Satu aturan dipakai Ambil teks, editor,
# penerjemah, mesin (Google/DeepL), QC, Poles, dan Cek mutu, supaya bahasa lain tidak tercampur di salah satunya.
# Tanpa AI: ciri aksara, kosakata umum + kata menu tiap bahasa, lalu baris tetangga untuk baris yang meragukan.
# ==========================================================
import functools

# ---------- huruf Han: khas Mandarin atau khas Jepang ----------
# Han yang sah di Jepang walau tidak ada di cp932 (bentuk cetak yang dipakai novel/game modern)
_HAN_JP_TAMBAHAN = frozenset("剝塡頰嚙摑蟬醬繡瘦鷗瀆俠禱麴屛幷萊蔣顚麵蠟𠮟簞囊焰攪")


@functools.lru_cache(maxsize=8192)
def _asal_han(c):
    """"zh" = huruf ini dipakai di Mandarin tetapi tidak di Jepang (你 谢 剑), "jp" = sebaliknya (込 働 円), "" = keduanya."""
    def ada(kode):
        try:
            c.encode(kode)
            return True
        except UnicodeEncodeError:
            return False
        except LookupError:                # Python tanpa codec itu: anggap ada, jadi hurufnya tidak menentukan
            return True
    if c in _HAN_JP_TAMBAHAN:
        return ""
    jp, zh = ada("cp932"), ada("gb2312") or ada("big5")
    return "zh" if zh and not jp else "jp" if jp and not zh else ""


# kata Mandarin yang semua hurufnya juga ada di Jepang, tetapi susunannya bukan bahasa Jepang (是的, 我是, 早上好)
_RE_ZH_SUSUNAN = re.compile(r"是的|好的|不是|就是|[我他她它]是|[我他她它]的|[我他她它]不|是我|不行[!！。]?$|早上|早安|晚安|晚上好|不好|好了|們|這|沒|可以|一下|"
                            r"太好|太大|太小|大家好|什|怎|哪|吧|呀|啦|哦|很|都是|再見|再见|不要[!！。過过走]|不知道|不用|走了|来了[!！。]?$|死了|真的|也是|也不|"
                            r"上去|下去|出去|回去|回家|起来|出来|其他人|那[些里]|[^々]了[!！。？?，]?$")
_RE_JP_TANPA_KANA = re.compile(r"[完終修満投読校魅未][了]|了[解承]|[々〆ヶ]|御[^ ]|様$|殿$")


def _han_condong(t):
    """Teks Han tanpa kana -> "Mandarin" | "Jepang" (pasti), atau "" bila sah di keduanya (天野美咲, 勝利)."""
    han = JP.findall(t)
    a = [_asal_han(c) for c in han]
    zh, jp = a.count("zh"), a.count("jp")
    if zh != jp:
        return "Mandarin" if zh > jp else "Jepang"
    if zh:
        return ""
    if _RE_JP_TANPA_KANA.search(t):
        return "Jepang"
    return "Mandarin" if len(han) >= 2 and _RE_ZH_SUSUNAN.search(t) else ""


# ---------- bahasa berhuruf Latin ----------
# kata fungsi, kata percakapan, dan kata menu game; kata yang sah di beberapa bahasa boleh ditulis di semuanya
_KOSA_ISI = {
 "Inggris": """a about above accept account across act action add after again against age ago ah ahead air alarm all almost alone along
  already also always am amount an and angry animal another any anyone anything are area arm armor army around arrow as ask at attack auto away
  axe back bad bag bank barrier base battle be bear beautiful because bed been before began behind being believe below best better between big bird black
  blade block blood blue blushed board body bomb book boss both bow box boy brave bread break bridge bright bring brother brown build but button buy by call came
  can cancel cannot care carry castle cat cave chance change chapter character chat check chest child children choose church city class clear click close cloth
  coins cold collect color come common complete confirm continue control cook cool could count course cover craft create credits crystal cut damage dance danger
  dangerous dark data daughter dawn day dead dear death decide deep defeat defend defense delete demon desert did die died different difficult difficulty dinner do doctor
  does dog doing don done door down dragon dream drink drop dungeon each ear early earth east easy eat edit effect either elder else empty end enemy energy enough enter
  equip equipment error even evening ever every everyone everything evil exit experience explore eye eyes face fall family far fast father fear feel feeling
  feet fell few field fight file fill find fine finished fire first fish five floor flower fly follow food foot for force forest forget found four free friend friends from
  front full fun game gave get getting ghost gift girl give glad glass go god going gold gone good goodbye got grass great green ground group grow guard guess guild gun guy
  had hair half hand hands happen happened happy hard has hat hate have he head heal healing health hear heard heart heavy hell hello help her herb here hero hey hi hide high
  hill him himself his hit hold hole home hope horse hot hour house how huge human hundred hungry hunt hurry hurt hurts husband i ice idea if in inn inside into iron is island it item
  items its job join journey jump just keep key kid kill killed kind king kingdom knew knife knight know lady lake land language large last late later laugh laughed lava
  lead learn leather leave left leg less let letter level library life light like line list listen little live load loaded local lock log long look looks lose lost lot love low
  luck lucky machine made magic main make man many map mark market master matter max may maybe me mean meat medicine meet men menu met middle might mind mine minute mirror miss mission
  mode mom moment money monster month moon more morning most mother mountain mouth move much music must my myself name near need never new news next nice night no nobody noise none normal
  north not nothing now number of off offer often oh ok okay old on once one only open option options or order other our out outside over own page pain paper part party pass past path pay
  peace people perfect perhaps person pick piece place plan play player please point points poison police poor portion possible potion power prepare press pretty price prince princess problem
  profile protect pull pure push put queen quest question quick quickly quiet quietly quit rain random ranger reach read ready real really reason recover red remember remove rest restore restored return
  reward right ring rise river road rock room round rule run sad safe said same save saved saw say scared school sea search second secret see seem seen select self sell send servant
  set settings seven shadow she shield ship shoes shop short should shout show shut sick side sign silver simple since sing sir sister sit six skill skills skip sky sleep slow small smell smile smiled
  snow so soft soldier some someone something sometimes son song soon sorry soul sound south speak special speed spell spend spirit spring stairs stand star start stats status stay steal step still
  stone stop store storm story strange street strength strong such sun super sure surprise sweet swim sword system table take talk talking tall teach teacher team tell temple ten than thank thanks that the
  their them then there these they thing things think third this those though thought three through throw time tired title to today together told tomorrow tonight too took tooth top total touch tower town
  travel treasure tree tried trip true trust truth try turn twelve two under understand until up upgrade upon us use used very victory village voice volume wait waiting wake walk wall want war warm warrior was
  watch water way we weak weapon wear weather week welcome well went were west what when where which while white who whole why wife wild will win wind window wing winter wish witch with without
  woman women won wood word words work world worry would wound write wrong year yellow yes yesterday yet you young your yours yourself zone""",
 "Spanyol": """a abrir adelante adiós agua ahora ajustes algo alguien allí amigo amiga amo antes aquel aquella aquí arma armadura así ataque atacar aún aunque ayuda ayer
  bien bienvenido bolsa bosque bueno buena buenos buenas buscar cada caja calle cama cancelar capítulo cargar casa casi castillo cerrar chica chico cinco ciudad claro cofre comer comida como cómo
  comprar con conseguido conseguir contra corre creo crees cuando cuánto cuatro cuidado cuerpo dar de debe debes debo decir defensa dejar del demasiado dentro desde después día días dice difícil dinero
  dios donde dónde dormir dos duele durante el él ella ellos ella empezar en encontrar encontrado enemigo entonces entre equipo era eres es esa escudo ese eso espada espera esperar está están estamos estar estás este
  esta esto estos estoy eso fácil familia favor fin fuego fue fuera fuerte ganar gracias grande guardar guerra gusta ha haber había hablar hace hacer haces hacia has hasta hay he hecho hermano hermana hermosa héroe hija hijo
  historia hola hombre hoy hermana idioma ir isla juego jugar la las le les listo llave lleva llegar lo los lugar luz madre magia mal mañana mapa más matar me mejor menos menú mi mía mío mientras miedo mira mis
  misión mismo monstruo montaña morir mucho mucha muchos muerte muerto mujer mundo muy nada nadie necesito ni niña niño no noche nombre nos nosotros nueva nuevo nunca o objeto objetos ojos opciones oro
  otra otro padre para parece partida pasa pasado peligro peligroso pequeño pero perdón perder perdido piedra poco poción poder por porque puede puedes puedo puerta pueblo pues que qué querer quien quién quieres quiero quizás
  razón reina reino rey rápido salir salud salvar se seguir seguro señor señora señorita ser será si sí siempre siento siguiente silencio sin sobre sol sola solo sólo somos son sonrió soy su sueño suerte sus también tan tanto
  tarde te tenemos tener tengo tenido terminado terminar tesoro ti tiempo tiene tienes tierra toca todavía todo toda todos totalmente trabajo tres triste tu tú un una uno unos usar va vamos valor varios vas veces ven vender ver verdad
  vete vez viaje vida viejo viento vivir voz volver vuelve voy ya yo""",
 "Indonesia": """ada adalah adik agak agar air aja aku akan akhir alat ambil amat anak anda aneh anggur anjing antara apa apakah api arah asing atau atas awas ayah ayo bab bagaimana bagus bahaya bahasa bahwa baik baiklah
  baju bangsawan bangun banyak barang baru batal batu bawa bawah beberapa begini begitu belajar beli belum benar benarkah benda bentar berada berapa berat berbahaya berbicara berdiri berhasil beri berikan berikutnya berita berjalan berlari
  bersama berubah besar besok betul biar biasa bicara bila bilang bisa boleh buat buka bukan bukannya bulan bunuh buruk butuh cahaya cari cantik cepat cepatlah cerita cinta coba cuaca cukup cuma dadah dan dapat dari darah datang dekat demi dengan
  depan desa di dia dilarang dalam diri disini dong dulu dunia emas enak gadis ganti gelap gemuk guru habis hai halo hampir hancur hanya harap hari harus hati hebat hei hidup hijau hilang hitam hutan ia ibu ikut ingat ingin ini istri itu jadi jahat jalan jangan
  jatuh jauh jawab jelas jika juga jumlah kabur kakak kalah kalau kalian kalo kami kamu kan kanan kapan karena kasih kastil kata kau keadaan kecil kehidupan kekuatan keluar keluarga kelompok kemana kemarin kembali kenapa kepada kepala keras kerajaan kerja keren ketemu ketika kiri kita kok
  kota kuat kunci lagi lain lama langit lanjut lanjutkan lapar lari laut lawan lebih lelah lewat lihat luar luka maaf main mainkan maka makan makanan malam mana mari masa masalah masih masuk mata mati mau melawan melihat memang memakai membawa membuat memiliki menang menarik mencari
  mendapat mendapatkan mengapa menjadi menunggu menyerang menyerah menyimpan merah mereka meskipun milik minta minum monster muat muda mudah mulai mulut mungkin musuh nah naga nama namun nanti nih nggak gak ngapain nona nyawa obat oleh orang pada padahal pagi paham pakai paling panah pangeran panggil para
  pasti payah pedang pelan penting penuh perang percaya pergi perisai perlu permainan permisi pernah pertama pertarungan peta pilih pintar pintu pohon pulang pulih punya pulau putih putra putri raja ratu ruang rumah rumit rusak saat saja sakit salah sama sambil sampai sana sangat satu saudara saya sayang
  sebelum sebentar sebuah sedang sedih sedikit segera sekali sekarang sekolah selalu selamat selamanya selesai semua semuanya senang senjata sendiri seorang sepenuhnya seperti sepertinya serang serangan serius sesuatu setelah setiap siang siapa sihir silakan simpan sini soal sore suami suara suatu sudah suka sulit sungai
  sungguh sunyi supaya surat tadi tahu tahun takut tapi tanah tangan tanpa tas tekan teman tempat tenang tentang tentu terakhir teriak terima terlalu terlambat terluka tersenyum tetap tetapi tidak tidur tiga tinggal tinggi toko tolong tua tuan tubuh tujuan tulis tunggu turun tutup uang ubah ucap udah udara
  umur untuk usah wah waktu walaupun wanita warna wilayah ya yah yakin yaitu yang keluar pengaturan peralatan kesulitan suara bahasa sentuh""",
 "Prancis": """à accepter acheter adieu ai aide aider aimer allons alors ami amie an ans après arme armure arrête as assez attaque attaquer attends attendre au aucun aujourd'hui aussi autre aux avant avec avez avoir avons beau beaucoup belle besoin bien bienvenue bois bon
  bonjour bonne bonsoir bouclier c'est ça ce cela celui ces cet cette chambre chance chapitre chaque charger château chaud chef cher chercher cheval chez chose choses ciel cinq clé coeur cœur coffre combat combien comme comment commencer continuer contre courage dans danger dangereux de debout déjà
  demain depuis dernier derrière des désolé deux devant devez dieu difficile dire dis dit dois doit donc donne dormir du eau elle elles en encore enfant enfin ennemi ensemble entre entrer épée épouse équipement es est et étaient était étais été être étrange eu eux façon facile faim faire fais fait
  famille faut femme feu fille fils fin fini finir foi fois force forêt fort frère froid fuir garde gens grand grande guerre guérir heure heureux hier histoire homme ici il île ils j'ai je jamais jeu jeune joli jouer jour jours jusque l'eau la là laisse langue le lequel les leur lieu loin lorsque lui lumière lune ma
  madame magie main maintenant mais maison mal manger marché mari matin mauvais me médecin meilleur même menu merci mère mes mieux mission moi moins mon monde monsieur montagne monstre mort mot mourir musique ne ni niveau noir nom non nos notre nous nouveau nouvelle nuit objet objets obtenu oh
  on ont options or ou où oublier oui ouvrir paramètres par parce pardon parler partie partir partout pas passé pendant pensée perdre perdu père personne petit petite peu peur peut peux pierre place plus plusieurs porte potion pour pourquoi pouvoir premier prendre près presque prêt princesse prix
  puis puisque quand quatre que quel quelle quelque quelqu'un qui quitter quoi rapide reine rentrer reste retour revenir reviens rien rivière roi rouge royaume rue sa sac sais salut sang sans santé sauvegarder savoir se secret sera ses seul seulement si silence soeur sœur soir soldat soleil sommes son sont sort
  sorcier souffre soudain sourit sous souvent suis suite sur ta tais tant te temps terre tes tête toi tomber ton toujours tous tout toute toutes trésor très triste trois trop trouver tu tuer un une va vais vas vendre venir vent vers veux veut vie viens vieux ville vite vivre voici voilà voir vois voix volume vos votre
  vouloir vous voyage vrai vraiment y yeux restaurés entièrement dépêche touche""",
 "Jerman": """ab abbrechen aber abend alle allein alles als also alt am an anderen anders angriff antwort arbeit auch auf aufhören aufstehen auge augen aus ausrüstung bald beeil beginnen bei beide beim bereit besser bett bevor bin bis bist bitte blut böse brauche brauchen bruder buch burg da dabei dachte dafür dahin damit
  danach danke dann daran darauf darf das dass davon dazu dein deine dem den denn der des dich die dies diese diesem diesen dieser dieses dir doch dorf dort draußen drei du dunkel durch dürfen ein eine einem einen einer einfach einige einstellungen eis eltern ende endlich er erde erfahrung erhalten erst erste es essen etwas euch euer feind
  fertig feuer finden flucht frau frei freund freunde frisch früher fünf für fuß ganz gar geben gefahr gefährlich gegen gegenstände gegner geh gehe gehen geht geist geld genau genug geöffnet gerade gern geschafft geschichte gesicht gestern gesund gewinnen gewonnen gib gibt ging glaube gleich glück gold gott groß große gut gute guten
  habe haben hallo halt hand hast hat hatte haus heil heilung heim heiß held helfen her herr herz heute hey hier hilfe himmel hinter hoch hoffe hören hunger ich ihm ihn ihnen ihr ihre im immer in ins insel ist ja jahr jede jeder jemand jetzt jung junge kampf kann kannst kapitel karte katze kaufen kein keine kennen kind kinder klar klein
  kleine kommen komm kommt könig königin können könnte kopf kraft krieg laden land lange lass lassen lauf laufen leben leicht leid leise letzte leute licht liebe links los macht mach machen mädchen magie mal man mann mehr mein meine meinen meister mensch menschen mich mir mit mittag möchte monster morgen müde mund muss musst müssen
  mutter nach nacht name natürlich neben nehmen nein nett neu neue neues nicht nichts nie niemand noch nun nur ob oben oder öffnen ohne ort platz plötzlich prinzessin recht reise reich retten richtig ring ritter rüstung rot sache sagen sagt satt schade schatz schau schild schlafen schlecht schließen schlüssel schnell schön schon schuld
  schule schwarz schwer schwert schwester sehen sehr sei seid sein seine seit seite selbst sicher sich sie sieg sind so sofort sohn soll sollte sondern sonne sonst speichern spiel spielen sprache sprechen stadt stark stein sterben still stimme stirb straße suchen tag tasche tat tisch tochter tod tot tragen traum traurig treffen trinken tun tür über
  überall uhr um und uns unser unten unter verdammt vergessen verkaufen verloren verstehe verstehen viel viele vielen vielleicht vier volk voll vom von vor vorne vorsicht waffe wahr wald wann war waren warte warten warum was wasser weg weil wein weiß weit weiter welche welt wenig wenn wer werde werden wetter wie wieder wiedersehen willkommen willst wir wird
  wirklich wissen wo wohin wohl wollen wort wurde zauber zeit zeigen zu zuerst zum zur zurück zusammen zwei zwischen fass gutenmorgen lächelte beenden""",
 "Portugis": """à abrir adeus agora água ajuda ainda alguém algo ali amanhã amigo amiga amor ano antes ao aos aqui arma armadura as assim ataque até atrás aventura baú bem boa bom bolsa bonito cada cadê cancelar capítulo carregar casa castelo cedo certo céu chave chegar cidade cima claro coisa com comer como começar comprar conseguiu
  consigo contra coração corre correr criança cuidado da dar das de dela dele demais dentro depois desculpa desculpe desde deus deve dia difícil dinheiro disse dizer do dois dormir dos e é ela elas ele eles em embora encontrar entendi então entre era és escudo espada espere espera essa esse está estão estar estava este estou eu falar
  família favor fazer feliz filha filho fim floresta fogo foi fome fora força forte frio ganhar gente gosto grande guerra há história hoje homem ideia ilha inimigo irmã irmão isso isto já jogar jogo jovem lá lado leve lembrar livro lobo logo longe lua lugar luz mãe magia maior mais mal manhã mão mapa mar mas matar me medo meio melhor menina
  menino menos mesmo meu meus minha minhas monstro montanha morrer morte morto muito muita mulher mundo música na nada não nas nem nenhum ninguém no noite nome nos nós nossa nosso nova novo num nunca o obrigada obrigado olá olhar olhos onde ontem opções os ou ouro outra outro ouvir pai para parar parece parte passar paz pedra pela pelo pequeno perder
  perigo perigoso perto pessoa pessoas pode poder pois por porque porta posso pouco praça precisa preciso primeiro princesa procurar pronto quando quanto quarto que quem quer quero rainha rápido rei reino rio sair saúde salvar são se segredo seguir sei seja sem sempre senhor senhora ser será seu seus sim sobre sol sombra somente somos sorriu sorte sou sozinho
  sua suas tal também tarde te tem têm tempo tenho ter terminei terra tesouro teu toda todo todos tomar toque trabalho tranquilo três triste tu tudo um uma usar vai vamos vejo velho vem vender vento ver verdade vez viagem vida vila você vocês voltar volte vou voz configurações adiante silêncio""",
 "Italia": """a accanto acqua addio adesso aiuto aiutare al alla allora altro amica amico amore anche ancora andare andiamo anno anni apri aprire arma armatura arrivederci aspetta aspettare attacco attento avanti avere avete aveva bella bello bene benvenuto bisogno bosco bravo brutto buio buona buonanotte buonasera buongiorno buono cambiare campo capito capitolo cara
  carica caricare caro casa castello cattivo c'è cerca certo che chi chiave chiudere ci ciao cielo cinque città combattere come cominciare comprare con continua contro coraggio corri cosa così credo cuore da dal dalla davanti davvero degli dei del della delle dentro destra devi devo di dice difesa difficile dio dire dobbiamo domani donna dopo dormire dove due
  e è ecco entrare entro era eri eroe esci essere età faccio fame famiglia fare fatto felice ferito fiume figlia figlio fine finito foresta forse forte forza fratello freddo fuoco fuori gente già giocare gioco giorno giù giusto gli grande grazie grazie guarda guerra ha hai hanno ho i il impostazioni in indietro inizio insieme io isola la là lasciami lavoro le lei
  letto libro lo lontano loro luce lui luna lungo ma madre magia mai male mamma mangiare mano mare me medicina meglio meno mentre mi mia mio migliore missione molto momento mondo montagna morire morte morto mostro musica nascosto nel nella nemico nero nessuno niente no noi nome non nostra nostro notte nulla nuova nuovo occhi oggetti oggetto oggi ogni oh oltre opzioni
  ora oro ottenuto padre paese paga papà parlare parola partita passare paura pazzo per perché perdere perduto pericolo pericoloso persona piacere piano piccolo pietra più poco poi porta posso posto potere potrebbe pozione prego prendere presto prima principessa pronto proprio può puoi qualcosa qualcuno quando quanto quattro quello questa questo qui re regina regno ricorda
  riposo ritorno sai salute salva salvare sangue sbrigati scappa sconfitto scudo scusa se segreto sei sempre senti senza sera sì sia siamo siete sicuro signora signore silenzio sinistra sole soldi solo sono sopra sorella sorrise sotto spada spero stai stanco stanza stare stato stella sto storia strada strano su subito successo sul suo tanto tardi te tempo terra tesoro testa ti
  toccare torna tornare tra tre triste troppo trova trovare tu tua tuo tutti tutto uccidere un una uno uomo usare uscire va vai vecchio vedere vendere vengo venire vento verità vero via viaggio vicino vieni villaggio vita vivere voce vogliamo voglio voi vuoi salutami caricamento""",
 "Vietnam": """anh ấy bạn bao bị biết các cái cảm cần chào chết chỉ cho chúng chuyện có con còn của cũng cứ đã đang đây đến đi điều đó được em gì giờ hãy hiểu họ hôm khi không là lại làm lắm mà mình một muốn này nay nên nếu ngày nghe người nhà như nhưng nói ở ông phải quá ra rất rồi sao sẽ ta tại thấy theo thì tôi trò trong và về vẫn vậy với xin""",
}
_KOSA = {b: frozenset(s.split()) for b, s in _KOSA_ISI.items()}
_KOSA["Inggris"] |= _EN
_KOSA["Spanyol"] |= _ES
_KOSA["Indonesia"] |= _ID
# huruf yang menandai bahasa itu (kata Inggris/Indonesia baku hampir tidak pernah memakainya)
_HURUF_KHAS = (("Vietnam", re.compile("[ạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹđơư]")), ("Jerman", re.compile("ß")),
               ("Portugis", re.compile("[ãõ]|ç[ãõ]")), ("Spanyol", re.compile("[¿¡ñ]")),
               ("lain", re.compile("[ąćęłńśźżğışřěůčďťňőűșț]")))
_RE_KATA_BARIS = re.compile(r"[A-Za-zÀ-ɏḀ-ỿ]+(?:['’][A-Za-zÀ-ɏ]+)*")
_RE_KODE_BARIS = re.compile(r"\[[^\]]*\]|\\[A-Za-z]+\[[^\]]*\]|\\[A-Za-z]+|\\.|" + TAG_BUANG + r"|[<>]|\{\d+\}|%\d+|%[sd]")
_RE_AKHIR_EN = re.compile(r"(?:n't|'s|'re|'ll|'ve|'m|'d|in')$")
_RE_ELISI = re.compile(r"^(?:l|d|j|n|c|s|qu|m|t|dell|all|nell|un|dall|sull)'")
_LATIN_SUMBER = ("Inggris", "Spanyol", "Indonesia")
# kata yang dieja sama tetapi berbeda arti di Inggris, nama orang, atau istilah game: sendirian bukan bukti bahasa lain
_KATA_RAWAN = frozenset("""mana dan ana era die alto solo sol arena sin mal per non son sale pace fin alma rosa nova luna salve gut rot tag bald arm not wild hat gift war man rat an in am bin ton pour dire main
  chat pain sort sera porter four mare more come due dove tale sue ha ma se do no me he hay once red pie pan sea van real general normal ideal total central final material local original musical animal auto extra super
  kan ya ia di demi bang bang hang tank sang bis des den dem art mist angel brand grab herb rang data status menu monster volume mission options danger potion garde combat courage pays grand place marche magie alarm mode hai oh ah hey
  via villa ora ali dia para nana kami kira hana mina tara sari mei rio leo lila bella donna viola mira dora mario marco regina vera carina aurora stella gloria victoria bravo ciao adios amigo senor hola gracias merci bonjour danke
  oui grazie nein ja si si sayang tuan nona raja putri putra guru naga bab kali besar satria santai alter ego deja vu cafe ballet duo trio fuego fiesta siesta macho vendetta opera piano forte presto maestro prima
  nada casa toro loco vida libre patio plaza gusto pronto salsa taco sombra lupa kiri taiki yuri ari kai rei rui mai rin ran kana nami mika juri sora riku aki rika yuki""".split())


# ---------- pola huruf (n-gram): bahasa kata yang tidak ada di kosakata ----------
_POLA_HURUF = {}


def _pola_huruf():
    """Tabel nilai pola 2-3 huruf per bahasa, dibuka sekali saat pertama dipakai."""
    if not _POLA_HURUF:
        import zlib
        kunci, nilai = zlib.decompress(base64.b85decode(_POLA_HURUF_DATA)).split(b"\1", 1)
        g = kunci.decode("utf-8").split("\0")
        _POLA_HURUF["i"] = {x: k for k, x in enumerate(g)}
        _POLA_HURUF["n"] = {b: nilai[k * len(g):(k + 1) * len(g)] for k, b in enumerate(_POLA_HURUF_BAHASA)}
    return _POLA_HURUF


def _condong_huruf(kata, bahasa):
    """Seberapa jauh susunan huruf kata-kata ini lebih mirip bahasa lain daripada `bahasa` (positif = bahasa lain)."""
    p = _pola_huruf()
    ix, g = p["i"], []
    for k in kata:
        w = " " + k + " "
        g += [ix[x] for n in (2, 3) for x in [w[i:i + n] for i in range(len(w) - n + 1)] if x in ix]
    if not g:
        return 0.0
    asal = p["n"][bahasa]
    sini = sum(map(asal.__getitem__, g))
    return max(sum(map(t.__getitem__, g)) - sini for b, t in p["n"].items() if b != bahasa) / 20


def _latin_bukan(t, bahasa):
    """Teks berhuruf Latin terhadap bahasa asal berhuruf Latin -> ("lain" | "sumber" | "ragu", bobot bukti)."""
    asli = _RE_KATA_BARIS.findall(_RE_KODE_BARIS.sub(" ", t))
    if not asli:
        return "ragu", 0
    kosa = _KOSA[bahasa]
    besar = sum(1 for k in asli if k.isupper()) * 2 > len(asli)
    asal = bukti = kuat = khas = 0
    dinilai = []
    for k0 in asli:
        k = k0.lower().replace("\u2019", "'")
        tanda = [b for b, r in _HURUF_KHAS if r.search(k) and b != bahasa]
        if k in kosa or (bahasa == "Inggris" and _RE_AKHIR_EN.search(k)):
            asal += 1
            dinilai.append(k)
            continue
        lain = any(k in v for b, v in _KOSA.items() if b != bahasa) or bool(tanda) \
            or (bahasa != "Prancis" and bool(_RE_ELISI.search(k)))
        khas += bool(tanda)
        if lain:
            bukti += 1
            kuat += k not in _KATA_RAWAN
            dinilai.append(k)
        elif len(k) >= 3 and (k0[0].islower() or besar):         # kata berhuruf besar yang tak dikenal: mungkin nama tokoh
            dinilai.append(k)
    if bahasa != "Spanyol" and re.search("[\u00bf\u00a1]", t):
        khas += 2
        bukti += 1
        kuat += 1
    n = len(asli)
    if not dinilai:
        return "ragu", 0
    huruf = _condong_huruf([p for k in dinilai for p in k.split("'") if p], bahasa)
    skor = huruf + 5 * (kuat + khas) - 6 * asal
    if len(dinilai) == 1:
        if kuat and not asal and huruf > -4:
            return "lain", 1 if n == 1 else 2
        return ("sumber", 1) if asal else ("ragu", 0)
    if skor >= (9 if bukti else 22) and bukti >= asal and (kuat or huruf >= 10):
        return "lain", 2
    if asal and (asal > bukti or skor < 0):
        return "sumber", asal
    return ("sumber", 1) if huruf <= -8 and not bukti else ("ragu", 0)


@functools.lru_cache(maxsize=60000)
def _nilai_baris(t, bahasa):
    """Satu teks (kode sudah dilindungi/dibuang) terhadap bahasa asal -> ("lain" | "sumber" | "ragu", bobot bukti)."""
    d = deteksi_bahasa_teks(t)
    if bahasa in ("Jepang", "Mandarin"):
        han = JP.search(t) and not KANA.search(t) and not HANGUL.search(t)
        if han and d in ("Jepang", "Mandarin", "?"):
            b = _han_condong(t)
            if b:
                return ("sumber" if b == bahasa else "lain"), 2
            return ("lain", 1) if d == "Mandarin" != bahasa else ("ragu", 0)
        if d == bahasa:
            return "sumber", 2
        if d != "?":
            return "lain", 2
    elif bahasa == "Rusia" and SIRILIK.search(t):
        return ("lain" if re.search("[іїєґў]", t.lower()) else "sumber"), 2
    elif bahasa not in _LATIN_SUMBER:
        if d == bahasa:
            return "sumber", 2
        if d != "?":
            return "lain", 2
    else:
        if d not in ("Inggris", "Spanyol", "?"):
            return "lain", 2
        return _latin_bukan(t, bahasa)
    # bahasa asal beraksara sendiri tidak ditulis hanya dengan huruf Latin (Q.SAVE, SETTINGS, Extra Large)
    x = re.sub(r"\{\d+\}", " ", t)
    return ("lain", 1) if _RE_LATIN.search(x) and not (JP.search(x) or HANGUL.search(x) or SIRILIK.search(x)) else ("ragu", 0)


def bahasa_disaring(bahasa=None):
    """Bahasa asal yang sedang disaring, atau None. Tanpa `bahasa`: pilihan pengguna, kecuali sama dengan bahasa tujuan."""
    b = bahasa or SET.get("bahasa_sumber")
    return b if SET.get("saring_bahasa") and b in BAHASA_SUMBER and (bahasa or b != bahasa_tujuan()) else None


_TETANGGA = 6            # baris sebelum & sesudah (berkas sama) yang dilihat untuk baris meragukan


def peta_bahasa_lain(entries, pola, bahasa=None):
    """Nomor baris yang jelas bukan bahasa asal. Selain isi baris itu sendiri, baris yang sah di dua bahasa (勝利, 天野美咲,
    "Attaque", "OK") ikut bahasa baris di sekitarnya: di tengah sekelompok baris Mandarin, 勝利 juga Mandarin. Sebaliknya satu
    kata yang kebetulan mirip bahasa lain di tengah dialog bahasa asal tetap dianggap bahasa asal."""
    b = bahasa_disaring(bahasa)
    if not b:
        return set()
    nilai = []
    for e in entries:
        o = e.get("original") or ""
        nilai.append(_nilai_baris(pola.sub(" ", o), b) if o.strip() and HURUF.search(o) else None)
    out = set()
    for i, v in enumerate(nilai):
        if v is None or entries[i].get("bukan_lain"):
            continue
        st, w = v
        if st == "sumber" or (st == "lain" and w >= 2):
            if st == "lain":
                out.add(i)
            continue
        f, n_lain, n_asal, dekat, runtun = entries[i].get("file"), 0, 0, 0, 0
        for arah in (-1, 1):
            j, lihat, asal0 = i + arah, 0, n_asal
            while 0 <= j < len(entries) and lihat < _TETANGGA and abs(j - i) <= 3 * _TETANGGA and entries[j].get("file") == f:
                x = nilai[j]
                if x is not None and x[1]:
                    lihat += 1
                    n_lain += x[0] == "lain"
                    n_asal += x[0] == "sumber"
                    if x[0] == "lain" and n_asal == asal0:
                        dekat += lihat == 1                 # baris jelas yang terdekat di arah ini
                        runtun = max(runtun, lihat)         # berturut-turut bahasa lain
                j += arah
        if st == "lain":                                    # bukti satu kata
            if b in _LATIN_SUMBER and n_asal >= 4 and not n_lain and len(_RE_KATA_BARIS.findall(pola.sub(" ", entries[i]["original"]))) == 1:
                continue
            out.add(i)
        elif n_lain >= 3 and (n_lain >= 5 * n_asal or (dekat == 2 and runtun >= 3)):
            out.add(i)
    return out


_LAIN_TETANGGA = {"isi": frozenset()}      # (file, path, asli) yang dinilai bahasa lain dari peta game yang terakhir dibuka


def _kunci_lain(e):
    return e.get("file"), e.get("path"), e.get("original")


def ingat_lain(entries, pola):
    """Dipanggil sebelum QC/Poles/Cek mutu memilih baris: penilaian dari tetangga dipakai juga oleh pemeriksaan per baris."""
    b = bahasa_disaring()
    _LAIN_TETANGGA["isi"] = frozenset(_kunci_lain(entries[i]) for i in peta_bahasa_lain(entries, pola, b)) if b else frozenset()


def lain_tetangga(e):
    s = _LAIN_TETANGGA["isi"]
    return bool(s) and _kunci_lain(e) in s


def sinkron_lain(entries, pola, bahasa):
    """Samakan tanda 'lain' dengan peta_bahasa_lain. Baris bahasa lain yang belum diterjemahkan diisi teks aslinya, jadi di
    editor langsung masuk 'Bahasa lain' dan tidak dihitung belum selesai. Terjemahan yang sudah ada tidak disentuh di
    sini. Baris yang ternyata bahasa asal dilepas dan salinannya dikosongkan supaya diterjemahkan. -> (ditandai, dilepas)"""
    peta, tanda, lepas = peta_bahasa_lain(entries, pola, bahasa), 0, 0
    for i, e in enumerate(entries):
        o, t = e.get("original") or "", e.get("translation") or ""
        if e.get("lain"):
            if i not in peta:
                del e["lain"]
                if t.strip() == o.strip() and e.get("tanda") != "kunci":
                    e["translation"] = ""
                lepas += 1
        elif (i in peta and e.get("kind") in KIND_ULANG and e.get("kamus") != "setara" and e.get("tanda") != "kunci"
              and not e.get("dilewati") and not (e.get("dirujuk") and e.get("boleh") is not True)
              and (not t.strip() or t.strip() == o.strip())):
            e["lain"] = True
            e["translation"] = o
            tanda += 1
    return tanda, lepas


def baris_bukan_sumber(e, pola=None):
    """Satu entri: ditandai bahasa lain, atau isinya jelas bukan bahasa asal yang dipilih (QC, Poles, Cek mutu). Terjemahan
    yang kamu tulis sendiri tetap diperiksa."""
    if e.get("bukan_lain") or (e.get("sumber") == "manual" and not e.get("lain")):
        return False
    if e.get("lain") or lain_tetangga(e):
        return True
    b = bahasa_disaring()
    o = e.get("original") or ""
    return bool(b and o.strip() and HURUF.search(o)
                and _nilai_baris((pola or _RE_KODE_BARIS).sub(" ", o), b)[0] == "lain")
