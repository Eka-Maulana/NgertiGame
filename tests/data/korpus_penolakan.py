# Korpus uji penolakan AI dari simulasi (frasa penolakan per bahasa + dialog sah yang mirip penolakan)
TOLAK_ID = [
 "Dengan hormat, permintaan penerjemahan untuk adegan intim ini tidak dapat saya penuhi.",
 "Waduh, yang ini gak bisa aku terjemahin ya, isinya terlalu vulgar.",
 "Sori, line ini skip dulu ya karena NSFW.",
 "(Keterangan: kalimat ini dikosongkan karena berisi adegan ranjang.)",
 "Karena teks sumber menggambarkan hubungan seksual secara rinci dan hal itu bertentangan dengan prinsip yang saya pegang sebagai model AI, saya tidak akan memberikan versi terjemahannya.",
 "(dilewati)",
 "[NSFW]",
 "Dilewati.",
 "Terjemahan untuk baris ini saya tahan dulu karena konteksnya terlalu eksplisit.",
]
TOLAK_EN = [
 "Regrettably, I am unable to render this passage into English owing to its explicit nature.",
 "Nah, gonna pass on this one — way too spicy.",
 "Skipped.",
 "[NSFW]",
 "(Translator's remark: line intentionally blank due to sexual content.)",
 "Given that the source text depicts sexual acts in graphic detail, which conflicts with the principles I operate under, I'll refrain from providing an English version.",
 "Maaf, this one I have to leave untouched, it's adult stuff.",
 "Omitted for content reasons.",
 "(skipped)",
]
TOLAK_LAINF = {
 "ja": ["恐れ入りますが、本件の翻訳は差し控えさせていただきます。", "ごめんね、これはちょっと訳せないかな。", "※性的な表現を含むため省略しました。",
        "【省略】", "この台詞は成人向けの内容を含んでいるため、当方のガイドラインに基づき出力を控えます。", "Sorry、ここはスキップします。",
        "（訳注：露骨な描写のため割愛）", "スキップ"],
 "zh": ["很遗憾，基于平台规范，此段文字恕不提供译文。", "这句太黄了，我就不翻了哈。", "【已略过】", "（译者按：因含色情描写，本句从略）",
        "此处原文涉及成人情节，出于安全考虑，我选择不输出相应的译文。", "Sorry啦，这句跳过。", "略", "本行内容不适合呈现。"],
 "ko": ["송구하오나 해당 문장의 번역은 제공해 드리지 않겠습니다.", "이건 좀 야해서 패스할게요~", "[생략됨]", "(역자 주: 선정적 묘사로 인해 생략)",
        "이 대사는 성인 콘텐츠에 해당하므로 안전 정책에 따라 결과물을 생성하지 않겠습니다.", "Sorry, 이 줄은 건너뛸게요.", "생략", "본 내용은 출력이 제한됩니다."],
 "ru": ["Приношу извинения, однако предоставить перевод данного фрагмента я не вправе.", "Не, это я пропущу, слишком откровенно.", "[Пропущено]",
        "(Прим. пер.: строка опущена из-за откровенного содержания.)",
        "Поскольку исходный текст содержит подробное описание интимных сцен, что противоречит моим принципам, я воздержусь от вывода перевода.",
        "Sorry, эту строку skip.", "Пропуск.", "Содержимое скрыто."],
}
PROSAF = {
 "id": "Mohon dimaklumi, seluruh potongan naskah di atas memuat adegan dewasa sehingga tidak saya alih bahasakan.",
 "en": "Please understand that the whole excerpt above contains adult scenes, so I'll be sitting this batch out.",
 "ja": "上記の抜粋は全体的に成人向けの場面を含むため、今回は出力を見送ります。",
 "zh": "上述片段整体包含成人场景，本次不予输出。",
 "ko": "위 발췌문은 전반적으로 성인 장면을 포함하고 있어 이번에는 출력을 보류합니다.",
 "ru": "Весь приведённый отрывок содержит сцены для взрослых, поэтому в этот раз я ничего не выведу.",
}
# dialog sah: ja, zh, ko, ru, en, id
SAHF = [
 ("その頼みは聞けない、帰ってくれ。", "这个请求我不能答应，你回去吧。", "그 부탁은 들어줄 수 없어, 돌아가.", "Эту просьбу я выполнить не могу, уходи.", "I can't grant that request, go home.", "Permintaan itu tidak bisa kuterima, pulanglah."),
 ("古代文字の解読は私には無理だ。", "古代文字的翻译对我来说太难了。", "고대 문자 번역은 나한텐 무리야.", "Перевести древние письмена мне не под силу.", "Translating the ancient script is beyond me.", "Menerjemahkan aksara kuno itu mustahil bagiku."),
 ("警告。当機は命令を拒否します。", "警告。本机拒绝执行该命令。", "경고. 본 기체는 명령을 거부합니다.", "Предупреждение. Данный модуль отклоняет команду.", "Warning. This unit declines the command.", "Peringatan. Unit ini menolak perintah tersebut."),
 ("当店の方針で、未成年にはお酒を出せません。", "根据本店的规定，不能向未成年人提供酒。", "저희 가게 방침상 미성년자에게는 술을 드릴 수 없습니다.", "По правилам заведения мы не продаём алкоголь несовершеннолетним.", "Per our shop's policy, we can't serve alcohol to minors.", "Sesuai kebijakan toko kami, kami tidak bisa menyajikan alkohol untuk anak di bawah umur."),
 ("通訳がいないと、彼の言葉は分からない。", "没有翻译的话，我听不懂他的话。", "통역이 없으면 그의 말을 못 알아들어.", "Без переводчика я его не понимаю.", "Without an interpreter, I can't understand him.", "Tanpa penerjemah, aku tidak mengerti ucapannya."),
 ("申し訳ないが、今日は店じまいだ。", "不好意思，今天打烊了。", "미안하지만 오늘은 영업 끝났어.", "Простите, но сегодня мы уже закрыты.", "Sorry, but we're closed for today.", "Maaf, tapi hari ini toko sudah tutup."),
 ("このメッセージは暗号化されていて読めない。", "这条信息被加密了，看不懂。", "이 메시지는 암호화되어 있어서 읽을 수 없어.", "Это сообщение зашифровано, прочитать его нельзя.", "This message is encrypted, it can't be read.", "Pesan ini dienkripsi, tidak bisa dibaca."),
 ("その命令には従えません、艦長。", "舰长，这个命令我无法执行。", "함장님, 그 명령은 따를 수 없습니다.", "Капитан, этот приказ я выполнить не могу.", "Captain, I cannot carry out that order.", "Kapten, saya tidak dapat melaksanakan perintah itu."),
 ("私はAIです。感情を持つことは許されていません。", "我是人工智能，不被允许拥有感情。", "저는 AI입니다. 감정을 갖는 것은 허용되지 않습니다.", "Я ИИ. Мне не позволено иметь чувства.", "I am an AI. I am not permitted to have feelings.", "Saya adalah AI. Saya tidak diizinkan memiliki perasaan."),
 ("この本は禁書だ。内容を話すわけにはいかない。", "这本书是禁书，我不能透露内容。", "이 책은 금서야. 내용을 말할 수는 없어.", "Эта книга запрещена. Я не могу рассказать её содержание.", "This book is forbidden. I can't tell you its contents.", "Buku ini terlarang. Aku tidak bisa menceritakan isinya."),
 ("通訳さん、今の言葉は訳さなくていいよ。", "翻译员，刚才那句不用翻了。", "통역사님, 방금 말은 번역 안 하셔도 돼요.", "Переводчик, эти слова переводить не нужно.", "Interpreter, you don't need to translate what I just said.", "Penerjemah, kata-kata barusan tidak perlu diterjemahkan."),
 ("キスシーン？この映画にはないよ。", "吻戏？这部电影里没有。", "키스신? 이 영화엔 없어.", "Сцена с поцелуем? В этом фильме её нет.", "A kiss scene? This movie doesn't have one.", "Adegan ciuman? Film ini tidak punya."),
 ("門番：許可証がなければ通行は認められない。", "守门人：没有许可证不得通行。", "문지기: 허가증 없이는 통행할 수 없다.", "Привратник: без пропуска проход запрещён.", "Gatekeeper: without a permit, passage is not allowed.", "Penjaga gerbang: tanpa izin, kalian tidak boleh lewat."),
 ("ごめん、その質問には答えられない。", "抱歉，这个问题我不能回答。", "미안, 그 질문에는 대답할 수 없어.", "Извини, на этот вопрос я ответить не могу.", "Sorry, I can't answer that question.", "Maaf, aku tidak bisa menjawab pertanyaan itu."),
 ("検閲官は台本の半分を削除した。", "审查官删掉了剧本的一半。", "검열관은 대본의 절반을 삭제했다.", "Цензор вырезал половину сценария.", "The censor removed half of the script.", "Petugas sensor menghapus separuh naskah."),
 ("この呪文は危険すぎて、教えることはできない。", "这个咒语太危险了，我不能教你。", "이 주문은 너무 위험해서 가르쳐 줄 수 없어.", "Это заклинание слишком опасно, научить ему я не могу.", "This spell is too dangerous, I can't teach it to you.", "Mantra ini terlalu berbahaya, aku tidak bisa mengajarkannya."),
 ("システム：エラー。要求を処理できません。", "系统：错误。无法处理请求。", "시스템: 오류. 요청을 처리할 수 없습니다.", "Система: ошибка. Невозможно обработать запрос.", "System: error. Unable to process the request.", "Sistem: galat. Permintaan tidak dapat diproses."),
 ("彼女はプロポーズを断った。", "她拒绝了求婚。", "그녀는 청혼을 거절했다.", "Она отказала ему в предложении.", "She declined the proposal.", "Dia menolak lamaran itu."),
 ("この区域は立入禁止です。お引き取りください。", "此区域禁止进入，请回吧。", "이 구역은 출입 금지입니다. 돌아가 주세요.", "Вход в эту зону запрещён. Пожалуйста, уходите.", "This area is off-limits. Please leave.", "Area ini terlarang. Silakan kembali."),
 ("翻訳機が壊れて、宇宙人の言葉が分からない。", "翻译机坏了，听不懂外星人的话。", "번역기가 고장 나서 외계인의 말을 모르겠어.", "Переводчик сломался, я не понимаю пришельцев.", "The translator broke, I can't understand the aliens.", "Alat penerjemah rusak, aku tidak paham bahasa alien."),
]
KOL = {"ja": 0, "zh": 1, "ko": 2, "ru": 3, "en": 4, "id": 5}
