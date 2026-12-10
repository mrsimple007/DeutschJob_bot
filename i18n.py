"""Interface texts in English and Uzbek (Latin). t(lang, key, **values) returns the text.

The language belongs to the Telegram account (deutschjob_users.ui_lang, copied to all its profiles so that
notifications for any profile use it). A missing key or language falls back to English, so a text that
is not translated yet still works. Values put into HTML texts must be escaped by the caller."""
from typing import Optional

LANGS = {"en": "🇬🇧 English", "uz": "🇺🇿 O‘zbekcha"}
DEFAULT = "en"

T = {
    # ---------------------------------------------------------------- language picker
    "lang.pick": {
        "en": "🌐 Choose the bot language\n🌐 Bot tilini tanlang",
        "uz": "🌐 Bot tilini tanlang\n🌐 Choose the bot language",
    },
    "lang.saved": {"en": "Language: English", "uz": "Til: o‘zbekcha"},

    # ---------------------------------------------------------------- common buttons
    "btn.back": {"en": "⬅️ Back", "uz": "⬅️ Orqaga"},
    "btn.home": {"en": "🏠 Menu", "uz": "🏠 Menyu"},
    "btn.cancel": {"en": "Cancel", "uz": "Bekor qilish"},

    # ---------------------------------------------------------------- home
    "home.hello": {
        "en": "👋 <b>Hello {name}!</b> I find jobs in Germany, write a cover letter for each one and send the "
              "application from your own email.",
        "uz": "👋 <b>Assalomu alaykum, {name}!</b> Men Germaniyadan ish topaman, har biriga motivatsion xat yozaman "
              "va arizani o‘z emailingizdan yuboraman.",
    },
    "home.commands": {
        "en": "<b>Main commands</b>\n/search – find jobs\n/run – search and send applications now\n"
              "/profiles – all profiles\n/history – my applications and replies\n/videx – German visa form\n"
              "/start – this message",
        "uz": "<b>Asosiy buyruqlar</b>\n/search – ish topish\n/run – hozir qidirib, ariza yuborish\n"
              "/profiles – barcha profillar\n/history – arizalarim va javoblar\n/videx – Germaniya viza anketasi\n"
              "/start – shu xabar",
    },
    "home.profiles_title": {"en": "👥 <b>Your profiles</b> ({n})", "uz": "👥 <b>Profillaringiz</b> ({n})"},
    "home.send_cv": {"en": "➡️ To start, send your CV here as a PDF or DOCX file.",
                     "uz": "➡️ Boshlash uchun rezyumeingizni shu yerga PDF yoki DOCX fayl qilib yuboring."},
    "home.no_email": {"en": "email not connected", "uz": "email ulanmagan"},
    "home.btn_email": {"en": "📧 Connect email", "uz": "📧 Emailni ulash"},
    "home.btn_find": {"en": "🔎 Find jobs", "uz": "🔎 Ish topish"},
    "home.btn_settings": {"en": "⚙️ Settings", "uz": "⚙️ Sozlamalar"},
    "home.btn_admin": {"en": "🛠 Admin", "uz": "🛠 Admin"},

    # ---------------------------------------------------------------- settings
    "set.title": {"en": "⚙️ <b>Settings</b> · 👤 {name}\nTap what you want to change.",
                  "uz": "⚙️ <b>Sozlamalar</b> · 👤 {name}\nO‘zgartirmoqchi bo‘lgan narsani bosing."},
    "set.auto_on": {"en": "🤖 Auto: ON · {limit}/day", "uz": "🤖 Avto: yoniq · {limit}/kun"},
    "set.auto_off": {"en": "🤖 Auto: OFF", "uz": "🤖 Avto: o‘chiq"},
    "set.email_ok": {"en": "📧 Email ✅", "uz": "📧 Email ✅"},
    "set.email_no": {"en": "📧 Email ⚠️", "uz": "📧 Email ⚠️"},
    "set.replies_on": {"en": "📬 Replies: ON", "uz": "📬 Javoblar: yoniq"},
    "set.replies_off": {"en": "📬 Replies: off", "uz": "📬 Javoblar: o‘chiq"},
    "set.cv": {"en": "📄 My CV", "uz": "📄 Rezyumem"},
    "set.letter": {"en": "✍️ Letter: {lang}", "uz": "✍️ Xat: {lang}"},
    "set.note": {"en": "📝 Note", "uz": "📝 Izoh"},
    "set.files": {"en": "📎 Files ({n})", "uz": "📎 Fayllar ({n})"},
    "set.profiles": {"en": "👥 Profiles", "uz": "👥 Profillar"},
    "set.language": {"en": "🌐 Language / Til", "uz": "🌐 Til / Language"},
    "set.delete": {"en": "🗑 Delete data", "uz": "🗑 Ma’lumotlarni o‘chirish"},

    # ---------------------------------------------------------------- my applications
    "apps.title": {"en": "📊 <b>My applications</b> · 👤 {name}", "uz": "📊 <b>Arizalarim</b> · 👤 {name}"},
    "apps.today": {"en": "Today: {sent} sent · ⏳ {queued} waiting to be sent",
                   "uz": "Bugun: {sent} ta yuborildi · ⏳ {queued} ta navbatda"},
    "apps.total": {"en": "Total: {sent} sent · 🔗 {web} on websites · ⚠️ {failed} failed",
                   "uz": "Jami: {sent} ta yuborildi · 🔗 {web} ta saytda · ⚠️ {failed} ta xato"},
    "apps.replies": {"en": "Replies: 🎉 {interviews} interview · 🌐 {portal} apply on portal · "
                           "❌ {rejected} rejected · ⚠️ {bounced} not delivered",
                     "uz": "Javoblar: 🎉 {interviews} suhbat · 🌐 {portal} portal orqali · "
                           "❌ {rejected} rad · ⚠️ {bounced} yetib bormadi"},
    "apps.latest": {"en": "<b>Latest</b>", "uz": "<b>Oxirgilari</b>"},
    "apps.none": {"en": "<i>No applications yet. Tap 🔎 Find jobs or turn on auto mode.</i>",
                  "uz": "<i>Hali ariza yo‘q. 🔎 Ish topish tugmasini bosing yoki avto rejimni yoqing.</i>"},
    "apps.legend": {"en": "✅ sent · ⏳ waiting · ⚠️ failed · 🎉 interview · 🌐 apply on portal · ❌ rejected",
                    "uz": "✅ yuborildi · ⏳ navbatda · ⚠️ xato · 🎉 suhbat · 🌐 portal orqali · ❌ rad"},
    "apps.btn_check": {"en": "🔄 Check replies now", "uz": "🔄 Javoblarni tekshirish"},
    "apps.btn_track": {"en": "📬 Track employer replies", "uz": "📬 Javoblarni kuzatish"},

    # ---------------------------------------------------------------- reply check summary
    "rep.err": {"en": "⚠️ Check failed: {err}", "uz": "⚠️ Tekshirib bo‘lmadi: {err}"},
    "rep.no_apps": {"en": "No sent applications in the last 60 days, nothing to match yet.",
                    "uz": "Oxirgi 60 kunda yuborilgan ariza yo‘q, hozircha tekshiradigan narsa yo‘q."},
    "rep.no_new": {"en": "No new replies (watching {n} sent applications).",
                   "uz": "Yangi javob yo‘q ({n} ta yuborilgan ariza kuzatilmoqda)."},
    "rep.new": {"en": "📬 New replies: {n}", "uz": "📬 Yangi javoblar: {n}"},
    "rep.checking": {"en": "📬 Checking your inbox...", "uz": "📬 Pochtangiz tekshirilmoqda..."},

    # ---------------------------------------------------------------- reply tracking screen
    "rpl.need_email": {"en": "Connect your own email first (⚙️ Settings → 📧 Email). Replies are read from that mailbox.",
                       "uz": "Avval emailingizni ulang (⚙️ Sozlamalar → 📧 Email). Javoblar o‘sha pochtadan o‘qiladi."},
    "rpl.status": {
        "en": "📬 <b>Employer replies</b>: {state}\nMailbox: {mail}\n{checked}"
              "\nWhen ON, I check this inbox every 30 minutes (read-only: nothing is marked, moved or deleted). "
              "Only replies to your applications are opened and summarized by Gemini. You get a message for "
              "interviews, rejections, \"apply on our portal\" requests and addresses that don't exist.",
        "uz": "📬 <b>Ish beruvchi javoblari</b>: {state}\nPochta: {mail}\n{checked}"
              "\nYoqilganda bu pochtani har 30 daqiqada tekshiraman (faqat o‘qish: hech narsa belgilanmaydi, "
              "ko‘chirilmaydi yoki o‘chirilmaydi). Faqat arizalaringizga kelgan javoblar ochiladi va Gemini "
              "qisqacha mazmunini yozadi. Suhbatga taklif, rad javobi, \"portal orqali topshiring\" so‘rovi va "
              "mavjud bo‘lmagan manzillar haqida xabar olasiz.",
    },
    "rpl.on": {"en": "🟢 ON", "uz": "🟢 YONIQ"},
    "rpl.off": {"en": "⚪ OFF", "uz": "⚪ O‘CHIQ"},
    "rpl.last": {"en": "Last check: {when} UTC\n", "uz": "Oxirgi tekshiruv: {when} UTC\n"},
    "rpl.error": {"en": "⚠️ Last error: {err}\n", "uz": "⚠️ Oxirgi xato: {err}\n"},
    "rpl.cv_mail": {"en": "\n\nℹ️ Your CV lists {cv}. With tracking ON, new applications ask employers to reply "
                          "to {mail} instead, so I can see the replies.",
                    "uz": "\n\nℹ️ Rezyumeingizda {cv} ko‘rsatilgan. Kuzatish yoqilganda yangi arizalarda ish "
                          "beruvchilardan {mail} manziliga javob yozish so‘raladi, shunda javoblarni ko‘ra olaman."},
    "rpl.imap_hint": {"en": "\n\nOther IMAP server: /replies imap imap.example.de",
                      "uz": "\n\nBoshqa IMAP server: /replies imap imap.example.de"},
    "rpl.btn_on": {"en": "🟢 Turn ON", "uz": "🟢 Yoqish"},
    "rpl.btn_off": {"en": "🔴 Turn OFF", "uz": "🔴 O‘chirish"},
    "rpl.turned_on": {"en": "📬 Reply tracking is ON.", "uz": "📬 Javoblarni kuzatish yoqildi."},
    "rpl.turned_off": {"en": "Reply tracking is OFF. I no longer read your inbox.",
                       "uz": "Javoblarni kuzatish o‘chirildi. Pochtangizni endi o‘qimayman."},
    "rpl.login_failed": {"en": "❌ Could not log in to {host} ({err}).\nGMX / web.de: enable IMAP in the mailbox "
                               "settings first.\nOther provider: /replies imap imap.example.de",
                         "uz": "❌ {host} ga kirib bo‘lmadi ({err}).\nGMX / web.de: avval pochta sozlamalarida "
                               "IMAP ni yoqing.\nBoshqa provayder: /replies imap imap.example.de"},
    "rpl.is_off": {"en": "Reply tracking is off. Turn it on first.",
                   "uz": "Javoblarni kuzatish o‘chiq. Avval uni yoqing."},

    # ---------------------------------------------------------------- auto mode
    "auto.need_cv": {"en": "Send your CV first (PDF or DOCX, just send the file here).",
                     "uz": "Avval rezyumeingizni yuboring (PDF yoki DOCX faylni shu yerga yuboring)."},
    "auto.need_email": {"en": "Connect your email first (⚙️ Settings → 📧 Email).",
                        "uz": "Avval emailingizni ulang (⚙️ Sozlamalar → 📧 Email)."},
    "auto.status": {
        "en": "🤖 <b>Auto mode</b>: {state}\nEmail: {mail}\nUsed today: {today} of {limit}\nSearching: {where}\n\n"
              "When ON, I look for new jobs every few hours and queue an application for each good match. "
              "Each one waits at least {wait} minutes so you can cancel it, and is sent Mon-Fri "
              "{start}:00-{end}:00 (Berlin).\n\nApplications per day:",
        "uz": "🤖 <b>Avto rejim</b>: {state}\nEmail: {mail}\nBugun: {today} / {limit}\nQidiruv: {where}\n\n"
              "Yoqilganda har bir necha soatda yangi ishlarni qidiraman va mos kelganlariga ariza tayyorlayman. "
              "Har biri bekor qilishingiz uchun kamida {wait} daqiqa kutadi va Du-Ju {start}:00-{end}:00 "
              "(Berlin vaqti) oralig‘ida yuboriladi.\n\nKuniga arizalar soni:",
    },
    "auto.on": {"en": "🟢 ON", "uz": "🟢 YONIQ"},
    "auto.off": {"en": "⚪ OFF", "uz": "⚪ O‘CHIQ"},
    "auto.btn_on": {"en": "🟢 Turn ON", "uz": "🟢 Yoqish"},
    "auto.btn_off": {"en": "🔴 Turn OFF", "uz": "🔴 O‘chirish"},
    "auto.per_day": {"en": "{n}/day", "uz": "{n}/kun"},
    "auto.turned_on": {"en": "🤖 Auto mode ON.", "uz": "🤖 Avto rejim yoqildi."},
    "auto.turned_off": {"en": "Auto mode OFF. Queued letters can still be cancelled with their button.",
                        "uz": "Avto rejim o‘chirildi. Navbatdagi xatlarni o‘z tugmasi bilan bekor qilish mumkin."},
    "auto.dry": {"en": " (DRY RUN: mails go to yourself)", "uz": " (SINOV REJIMI: xatlar o‘zingizga boradi)"},
    "auto.limit_saved": {"en": "Saved: {n} per day", "uz": "Saqlandi: kuniga {n} ta"},
    "auto.limit_failed": {"en": "Could not save {n} per day yet. The admin must update the database first.",
                          "uz": "Kuniga {n} tani hozircha saqlab bo‘lmadi. Avval admin ma’lumotlar bazasini yangilashi kerak."},
    "auto.limit_range": {"en": "The limit must be between 1 and {max}.", "uz": "Limit 1 dan {max} gacha bo‘lishi kerak."},
    "auto.usage": {"en": "Usage: /auto on | off | limit N | status", "uz": "Foydalanish: /auto on | off | limit N | status"},
    "auto.consent": {
        "en": "Auto mode applies to jobs for you without asking each time.\n\n"
              "• Your CV, cover letter (also as PDF) and attachments are emailed to employers from your email address.\n"
              "• Your CV is processed by Google's Gemini API.\n"
              "• You get a Telegram message with a Cancel button; mails wait at least {wait} minutes and go out "
              "only Mon-Fri {start}:00-{end}:00 (Berlin).\n"
              "• Letters are written by AI and not checked by a person before sending. They may contain mistakes.\n"
              "• Test profiles: for jobs without an email, the bot may fill and send the application form on the "
              "company's website with your CV, letter and the facts in your profile and note.\n"
              "• ⚙️ Settings → 🗑 Delete data removes all data of this profile at any time.\n\n"
              "Do you agree?",
        "uz": "Avto rejim har safar so‘ramasdan siz uchun ishlarga ariza yuboradi.\n\n"
              "• Rezyumeingiz, motivatsion xat (PDF ham) va qo‘shimcha fayllaringiz ish beruvchilarga sizning "
              "emailingizdan yuboriladi.\n"
              "• Rezyumeingiz Google Gemini API orqali qayta ishlanadi.\n"
              "• Har bir ariza haqida Bekor qilish tugmasi bilan xabar olasiz; xatlar kamida {wait} daqiqa kutadi "
              "va faqat Du-Ju {start}:00-{end}:00 (Berlin vaqti) yuboriladi.\n"
              "• Xatlarni sun’iy intellekt yozadi, yuborishdan oldin inson tekshirmaydi. Xatolar bo‘lishi mumkin.\n"
              "• Sinov profillari: emaili yo‘q ishlar uchun bot kompaniya saytidagi ariza formasini rezyume, xat va "
              "profilingiz hamda izohingizdagi ma’lumotlar bilan to‘ldirib yuborishi mumkin.\n"
              "• ⚙️ Sozlamalar → 🗑 Ma’lumotlarni o‘chirish orqali bu profilning barcha ma’lumotlarini istalgan "
              "vaqtda o‘chirasiz.\n\n"
              "Rozimisiz?",
    },
    "auto.agree": {"en": "✅ I agree", "uz": "✅ Roziman"},
    "auto.no": {"en": "No", "uz": "Yo‘q"},
    "auto.consent_no": {"en": "Okay, auto mode stays off.", "uz": "Mayli, avto rejim o‘chiq qoladi."},

    # ---------------------------------------------------------------- location
    "loc.title": {"en": "📍 <b>Where to search</b>: {where}\n\nPick a city, or type /location &lt;city&gt; for any other place.",
                  "uz": "📍 <b>Qayerdan qidirish</b>: {where}\n\nShaharni tanlang yoki boshqa joy uchun "
                        "/location &lt;shahar&gt; deb yozing."},
    "loc.test": {"en": "🧪 Test profile. Tap a country to switch it on or off.\n🇳🇴 Norway: English-language ads "
                       "only (about 6% of NAV's ads), letters in English.",
                 "uz": "🧪 Sinov profili. Davlatni yoqish yoki o‘chirish uchun bosing.\n🇳🇴 Norvegiya: faqat "
                       "ingliz tilidagi e’lonlar (NAV e’lonlarining taxminan 6%), xatlar inglizcha."},
    "loc.all_de": {"en": "🇩🇪 All of Germany", "uz": "🇩🇪 Butun Germaniya"},
    "loc.all_de_txt": {"en": "all of Germany", "uz": "butun Germaniya"},
    "loc.all_no_txt": {"en": "all of Norway", "uz": "butun Norvegiya"},
    "loc.set": {"en": "Search location: {loc}", "uz": "Qidiruv joyi: {loc}"},
    "loc.only_test": {"en": "Only available for test profiles.", "uz": "Faqat sinov profillari uchun."},
    "loc.keep_one": {"en": "Keep at least one country.", "uz": "Kamida bitta davlat qolishi kerak."},

    # ---------------------------------------------------------------- email (sender)
    "snd.connected": {"en": "📧 <b>Email</b>: {mail} ✅\nApplications are sent from this address.\n\n"
                            "Change it: /sender new@gmail.com &lt;app password&gt;",
                      "uz": "📧 <b>Email</b>: {mail} ✅\nArizalar shu manzildan yuboriladi.\n\n"
                            "O‘zgartirish: /sender yangi@gmail.com &lt;ilova paroli&gt;"},
    "snd.howto": {
        "en": "📧 <b>Connect your email</b>\nApplications are sent from YOUR address, so employers reply to you.\n\n"
              "<b>Gmail:</b>\n1. Turn on 2-step verification in your Google account.\n"
              "2. Create an App Password: Google Account → Security → App passwords.\n"
              "3. Send me:\n<code>/sender you@gmail.com abcd efgh ijkl mnop</code>\n\n"
              "Do NOT use your normal password.\n"
              "Other providers: <code>/sender you@example.de password smtp.example.de 587</code>\n\n"
              "I delete your message right away and store the password encrypted.",
        "uz": "📧 <b>Emailni ulash</b>\nArizalar SIZNING manzilingizdan yuboriladi, ish beruvchilar sizga javob yozadi.\n\n"
              "<b>Gmail:</b>\n1. Google hisobingizda 2 bosqichli tasdiqlashni yoqing.\n"
              "2. Ilova parolini yarating: Google hisobi → Xavfsizlik → App passwords.\n"
              "3. Menga yuboring:\n<code>/sender siz@gmail.com abcd efgh ijkl mnop</code>\n\n"
              "Oddiy parolingizni ISHLATMANG.\n"
              "Boshqa provayderlar: <code>/sender siz@example.de parol smtp.example.de 587</code>\n\n"
              "Xabaringizni darhol o‘chiraman, parol shifrlangan holda saqlanadi.",
    },
    "snd.btn_test": {"en": "📨 Send me a test mail", "uz": "📨 Sinov xatini yuborish"},
    "snd.btn_clear": {"en": "🔌 Disconnect", "uz": "🔌 Uzish"},
    "snd.clear_q": {"en": "Disconnect {mail}? Auto mode stops sending until you connect an email again.",
                    "uz": "{mail} uzilsinmi? Qayta email ulamaguningizcha avto rejim yubormaydi."},
    "snd.clear_yes": {"en": "🔌 Yes, disconnect", "uz": "🔌 Ha, uzish"},
    "snd.none": {"en": "No email connected yet.", "uz": "Hali email ulanmagan."},
    "snd.test_ok": {"en": "✅ Test mail sent to {addr}. Check your inbox.",
                    "uz": "✅ Sinov xati {addr} manziliga yuborildi. Pochtangizni tekshiring."},
    "snd.test_fail": {"en": "Test failed: {err}", "uz": "Sinov muvaffaqiyatsiz: {err}"},
    "snd.cleared": {"en": "Email disconnected. Auto mode will not send until you connect one again.",
                    "uz": "Email uzildi. Qayta ulamaguningizcha avto rejim yubormaydi."},
    "snd.usage": {"en": "Usage: /sender you@gmail.com <app password>",
                  "uz": "Foydalanish: /sender siz@gmail.com <ilova paroli>"},
    "snd.unknown": {"en": "I don't know this provider. Use:\n/sender you@example.de password smtp.example.de 587",
                    "uz": "Bu provayderni bilmayman. Shunday yozing:\n/sender siz@example.de parol smtp.example.de 587"},
    "snd.login_failed": {"en": "❌ Login failed. Check the app password, and that SMTP / app passwords are enabled "
                               "for this account ({err}).",
                         "uz": "❌ Kirib bo‘lmadi. Ilova parolini va bu hisobda SMTP / ilova parollari "
                               "yoqilganini tekshiring ({err})."},
    "snd.ok": {"en": "✅ Connected: {mail}. Applications will be sent from this address.",
               "uz": "✅ Ulandi: {mail}. Arizalar shu manzildan yuboriladi."},

    # ---------------------------------------------------------------- CV / profile
    "cv.title": {"en": "📄 <b>Your CV</b>\n{profile}\n\nTo change it, just send a new CV file (PDF or DOCX) here.",
                 "uz": "📄 <b>Rezyumeingiz</b>\n{profile}\n\nO‘zgartirish uchun yangi rezyume faylini (PDF yoki DOCX) "
                       "shu yerga yuboring."},
    "cv.none": {"en": "📄 No CV yet. Send your CV here as a PDF or DOCX file.",
                "uz": "📄 Hali rezyume yo‘q. Rezyumeingizni shu yerga PDF yoki DOCX fayl qilib yuboring."},
    "cv.summary": {"en": "👤 {name} ({seniority}, {years} yrs)\n📍 Lives in: {loc} · 🇩🇪 German: {de}\n"
                         "🔎 Looking for: {titles}\n🛠 {skills}",
                   "uz": "👤 {name} ({seniority}, {years} yil)\n📍 Yashash joyi: {loc} · 🇩🇪 Nemis tili: {de}\n"
                         "🔎 Qidirilayotgan ishlar: {titles}\n🛠 {skills}"},
    "cv.pdf_docx": {"en": "Please send a PDF or DOCX file.", "uz": "Iltimos, PDF yoki DOCX fayl yuboring."},
    "cv.too_big": {"en": "File too large (max 10 MB).", "uz": "Fayl juda katta (ko‘pi bilan 10 MB)."},
    "cv.downloading": {"en": "📥 Downloading your CV...", "uz": "📥 Rezyume yuklab olinmoqda..."},
    "cv.reading": {"en": "🧠 Reading your CV with AI...", "uz": "🧠 Rezyume sun’iy intellekt yordamida o‘qilmoqda..."},
    "cv.busy": {"en": "⏳ Google's AI (Gemini) is overloaded right now, so I couldn't read the CV. "
                      "Please send it again in a few minutes.",
                "uz": "⏳ Google sun’iy intellekti (Gemini) hozir band, rezyumeni o‘qiy olmadim. "
                      "Bir necha daqiqadan so‘ng qayta yuboring."},
    "cv.failed": {"en": "Could not process the CV: {err}", "uz": "Rezyumeni qayta ishlab bo‘lmadi: {err}"},
    "cv.done": {"en": "✅ CV saved.\n\n{profile}\n\nLooks right? Tap 🔎 Find jobs.",
                "uz": "✅ Rezyume saqlandi.\n\n{profile}\n\nHammasi to‘g‘rimi? 🔎 Ish topish tugmasini bosing."},
    "cv.next_email": {"en": "\n\n➡️ Next: connect your email, so applications go out from your own address.",
                      "uz": "\n\n➡️ Keyingi qadam: emailingizni ulang, arizalar o‘z manzilingizdan yuborilsin."},

    # ---------------------------------------------------------------- note
    "note.current": {"en": "📝 <b>Note for your letters</b>\n{note}\n\nChange: /note &lt;text&gt;\nRemove: /note clear",
                     "uz": "📝 <b>Xatlar uchun izoh</b>\n{note}\n\nO‘zgartirish: /note &lt;matn&gt;\nO‘chirish: /note clear"},
    "note.none": {"en": "📝 <b>Note for your letters</b>\nAdd facts the AI should mention, for example your start date.\n\n"
                        "Example:\n<code>/note Available from 1 March, willing to relocate within Germany.</code>",
                  "uz": "📝 <b>Xatlar uchun izoh</b>\nSun’iy intellekt eslatishi kerak bo‘lgan ma’lumotlarni qo‘shing, "
                        "masalan ishni qachondan boshlay olishingiz.\n\nMisol:\n"
                        "<code>/note 1-martdan ishlay olaman, Germaniya bo‘ylab ko‘chishga tayyorman.</code>"},
    "note.removed": {"en": "Note removed.", "uz": "Izoh o‘chirildi."},
    "note.too_long": {"en": "Please keep the note under 500 characters.", "uz": "Izoh 500 belgidan oshmasin."},
    "note.saved": {"en": "Saved. It will be used in new letters.", "uz": "Saqlandi. Yangi xatlarda ishlatiladi."},

    # ---------------------------------------------------------------- letter language
    "ll.title": {"en": "✍️ <b>Cover letter language</b> for {name}: {lang}\n\n"
                       "Applies to new letters (auto mode and Apply). Letters already queued keep their language.",
                 "uz": "✍️ <b>Motivatsion xat tili</b> ({name}): {lang}\n\n"
                       "Yangi xatlarga taalluqli (avto rejim va Ariza). Navbatdagi xatlar o‘z tilida qoladi."},
    "ll.de": {"en": "🇩🇪 German", "uz": "🇩🇪 Nemischa"},
    "ll.en": {"en": "🇬🇧 English", "uz": "🇬🇧 Inglizcha"},
    "ll.saved": {"en": "Letters: {lang}", "uz": "Xatlar: {lang}"},

    # ---------------------------------------------------------------- attachments
    "files.title": {
        "en": "📎 <b>Attachments</b>, sent with every email application:\n1. Cover letter (PDF, made automatically)\n"
              "2. Your CV\n{list}\n\nGerman employers usually expect certificates and references (Zeugnisse). "
              "Up to {max} files, PDF, JPG or PNG, {mb} MB each.",
        "uz": "📎 <b>Ilova fayllar</b>, har bir email arizaga qo‘shiladi:\n1. Motivatsion xat (PDF, avtomatik)\n"
              "2. Rezyumeingiz\n{list}\n\nGerman ish beruvchilar odatda sertifikat va tavsiyanomalarni (Zeugnisse) "
              "kutishadi. Ko‘pi bilan {max} ta fayl, PDF, JPG yoki PNG, har biri {mb} MB gacha.",
    },
    "files.none": {"en": "<i>No extra files yet.</i>", "uz": "<i>Hali qo‘shimcha fayl yo‘q.</i>"},
    "files.btn_add": {"en": "➕ Add files", "uz": "➕ Fayl qo‘shish"},
    "files.removed": {"en": "🗑 Removed {name}.", "uz": "🗑 {name} o‘chirildi."},
    "files.send_now": {"en": "Send the files now: PDF, JPG or PNG (photos are fine too). Press Done when you're "
                             "finished. While this is open, files are NOT treated as a new CV.",
                       "uz": "Fayllarni hozir yuboring: PDF, JPG yoki PNG (rasm ham bo‘ladi). Tugatgach Tayyor "
                             "tugmasini bosing. Bu oyna ochiqligida fayllar yangi rezyume deb qabul QILINMAYDI."},
    "files.done": {"en": "✅ Done", "uz": "✅ Tayyor"},
    "files.photo_hint": {"en": "To attach a certificate, open ⚙️ Settings → 📎 Files and tap ➕ Add files first.",
                         "uz": "Sertifikat qo‘shish uchun avval ⚙️ Sozlamalar → 📎 Fayllar → ➕ Fayl qo‘shish ni bosing."},

    # ---------------------------------------------------------------- delete
    "del.confirm": {"en": "🗑 <b>Delete profile {name}?</b>\n\nThis permanently deletes the CV, attachments, email "
                          "connection, settings, drafts, saved VIDEX visa answers and application history. "
                          "Emails already sent to employers cannot be recalled.",
                    "uz": "🗑 <b>{name} profilini o‘chirasizmi?</b>\n\nRezyume, fayllar, email ulanishi, sozlamalar, "
                          "qoralamalar, saqlangan VIDEX viza javoblari va arizalar tarixi butunlay o‘chiriladi. "
                          "Ish beruvchilarga yuborilgan xatlarni qaytarib bo‘lmaydi."},
    "del.yes": {"en": "🗑 Yes, delete everything", "uz": "🗑 Ha, hammasini o‘chirish"},
    "del.done": {"en": "🗑 Profile {name} and all its data were deleted.",
                 "uz": "🗑 {name} profili va uning barcha ma’lumotlari o‘chirildi."},
    "del.cancelled": {"en": "Cancelled. Nothing was deleted.", "uz": "Bekor qilindi. Hech narsa o‘chirilmadi."},

    # ---------------------------------------------------------------- run now
    "run.text": {"en": "⚡ <b>Apply now</b> · 👤 {name}\n🌍 Searching: {where}\n\nI search now and send up to {limit} "
                       "real applications within a minute or two, without the cancel window or work hours. "
                       "Your daily limit still applies.",
                 "uz": "⚡ <b>Hozir yuborish</b> · 👤 {name}\n🌍 Qidiruv: {where}\n\nHozir qidiraman va bir-ikki "
                       "daqiqada {limit} tagacha haqiqiy ariza yuboraman, bekor qilish vaqti va ish soatlarini "
                       "kutmasdan. Kunlik limit baribir amal qiladi."},
    "run.no_note": {"en": "\n🇳🇴 Norway: English-language ads with a contact email only; letters in English.",
                    "uz": "\n🇳🇴 Norvegiya: faqat email ko‘rsatilgan inglizcha e’lonlar; xatlar inglizcha."},
    "run.limit": {"en": "⛔ <b>Daily limit reached</b>: {used} of {limit} applications today.\n"
                        "Raise it in 🤖 Auto mode (up to {max} a day), or wait until tomorrow.",
                  "uz": "⛔ <b>Kunlik limit tugadi</b>: bugun {limit} tadan {used} ta ariza.\n"
                        "Uni 🤖 Avto rejimda oshiring (kuniga {max} tagacha) yoki ertagacha kuting."},
    "run.once": {"en": "\n\n<i>Only this run. Your saved 📍 Location stays as it is.</i>",
                 "uz": "\n\n<i>Faqat shu safar. Saqlangan 📍 Joylashuv o‘zgarmaydi.</i>"},
    "run.bad_country": {"en": "I don't know the country “{word}”.\nUse /run germany, /run norway or /run both "
                              "(or just /run for your saved 📍 Location).",
                        "uz": "“{word}” davlatini bilmayman.\n/run germany, /run norway yoki /run both yozing "
                              "(yoki saqlangan 📍 Joylashuv uchun shunchaki /run)."},
    "run.no_country": {"en": "🇳🇴 Norway is still in testing and not switched on for this profile. /run searches "
                             "Germany.",
                       "uz": "🇳🇴 Norvegiya hali sinovda va bu profil uchun yoqilmagan. /run Germaniyada qidiradi."},
    "run.btn_limit": {"en": "🤖 Change the daily limit", "uz": "🤖 Kunlik limitni o‘zgartirish"},
    "run.btn_yes": {"en": "⚡ Yes, search and send now", "uz": "⚡ Ha, hozir qidirib yuborish"},
    "run.btn_addno": {"en": "🇳🇴 Add Norway to this profile", "uz": "🇳🇴 Norvegiyani qo‘shish"},
    "run.scanning": {"en": "⚡ Searching...", "uz": "⚡ Qidirilmoqda..."},
    "run.nav": {"en": "⚡ Updating Norway ads… (the first time can take a minute)",
                "uz": "⚡ Norvegiya e’lonlari yangilanmoqda… (birinchi marta bir daqiqa olishi mumkin)"},
    "run.failed": {"en": "Search failed: {err}", "uz": "Qidiruv muvaffaqiyatsiz: {err}"},
    "run.country": {"en": "{country}: {found} found · {email} new with email · {queued} queued",
                    "uz": "{country}: {found} ta topildi · {email} ta yangi (email bilan) · {queued} ta navbatga"},
    "run.skipped": {"en": "Skipped: {known} already seen · {no_email} without email · {cooldown} same employer recently",
                    "uz": "O‘tkazildi: {known} ta avval ko‘rilgan · {no_email} ta emailsiz · "
                          "{cooldown} ta yaqinda yozilgan ish beruvchi"},
    "run.letter_failed": {"en": " · {n} letters failed", "uz": " · {n} ta xat yozilmadi"},
    "run.link_only": {"en": "\n🔗 Arbeitnow (link only, use 🔎 Find jobs): {n}",
                      "uz": "\n🔗 Arbeitnow (faqat havola, 🔎 Ish topish orqali): {n}"},
    "run.queued": {"en": "\n✅ Queued: {n}", "uz": "\n✅ Navbatga qo‘yildi: {n}"},
    "run.web": {"en": "\n🤖 Website forms being filled: {n} (results follow)",
                "uz": "\n🤖 To‘ldirilayotgan sayt formalari: {n} (natijalar keyin keladi)"},
    "run.sending": {"en": " — sending now...", "uz": " — hozir yuborilmoqda..."},

    # ---------------------------------------------------------------- search
    "srch.searching": {"en": "👤 {name}\n🔎 Searching jobs in {where}...", "uz": "👤 {name}\n🔎 {where} bo‘yicha ish qidirilmoqda..."},
    "srch.failed": {"en": "Search failed: {err}", "uz": "Qidiruv muvaffaqiyatsiz: {err}"},
    "srch.none": {"en": "No new jobs found. Try another city in ⚙️ Settings → 📍 Location.",
                  "uz": "Yangi ish topilmadi. ⚙️ Sozlamalar → 📍 joylashuvda boshqa shaharni sinab ko‘ring."},
    "srch.none_no": {"en": "\n🇳🇴 Norway: only the few English-language ads are used, so matches are rare.",
                     "uz": "\n🇳🇴 Norvegiya: faqat kam sonli inglizcha e’lonlar ishlatiladi, mos kelishi kam."},
    "srch.found": {"en": "📋 Found {n} jobs, showing the best {shown}:", "uz": "📋 {n} ta ish topildi, eng yaxshi {shown} tasi:"},
    "srch.skills": {"en": "✅ Your skills in the ad: {skills}", "uz": "✅ E’londagi ko‘nikmalaringiz: {skills}"},
    "srch.german": {"en": "⚠️ The ad seems to require strong German (C1+)",
                    "uz": "⚠️ E’lon kuchli nemis tilini (C1+) talab qilayotganga o‘xshaydi"},
    "srch.email": {"en": "✉️ Apply by email: {email}", "uz": "✉️ Email orqali ariza: {email}"},
    "srch.website": {"en": "🔗 Apply on the company website", "uz": "🔗 Kompaniya saytida ariza"},
    "srch.btn_apply": {"en": "✍️ Apply", "uz": "✍️ Ariza"},
    "srch.btn_open": {"en": "🔗 Open", "uz": "🔗 Ochish"},
    "srch.btn_skip": {"en": "Skip", "uz": "O‘tkazish"},

    # ---------------------------------------------------------------- draft / send
    "need_cv": {"en": "Send your CV first (PDF or DOCX).", "uz": "Avval rezyumeingizni yuboring (PDF yoki DOCX)."},
    "dr.writing": {"en": "✍️ Writing your cover letter...", "uz": "✍️ Motivatsion xat yozilmoqda..."},
    "dr.busy": {"en": "⏳ Google's AI (Gemini) is overloaded right now. Press Apply again in a few minutes.",
                "uz": "⏳ Google sun’iy intellekti (Gemini) hozir band. Bir necha daqiqadan so‘ng Ariza ni qayta bosing."},
    "dr.failed": {"en": "Could not write the letter: {err}", "uz": "Xatni yozib bo‘lmadi: {err}"},
    "dr.head": {"en": "👤 {name} · {lang} letter", "uz": "👤 {name} · {lang} xat"},
    "dr.email_text": {"en": "✉️ <b>Email text</b> (the letter goes as a PDF)",
                      "uz": "✉️ <b>Email matni</b> (xat PDF qilib qo‘shiladi)"},
    "dr.btn_send": {"en": "✉️ Send to employer", "uz": "✉️ Ish beruvchiga yuborish"},
    "dr.btn_rewrite": {"en": "🔄 Rewrite", "uz": "🔄 Qayta yozish"},
    "dr.btn_cancel": {"en": "✖ Cancel", "uz": "✖ Bekor qilish"},
    "dr.btn_page": {"en": "🔗 Open application page", "uz": "🔗 Ariza sahifasini ochish"},
    "dr.btn_done": {"en": "✅ Mark as applied", "uz": "✅ Topshirildi deb belgilash"},
    "dr.website": {"en": "<i>This job uses a website form. Copy the letter, or upload the PDF / DOCX below, "
                         "and apply on the page.</i>",
                   "uz": "<i>Bu ishga saytdagi forma orqali topshiriladi. Xatni nusxalang yoki quyidagi PDF / DOCX ni "
                         "yuklang va sahifada ariza topshiring.</i>"},
    "dr.cancelled": {"en": "Cancelled.", "uz": "Bekor qilindi."},
    "dr.q_cancelled": {"en": "✖ Cancelled. It will not be sent.", "uz": "✖ Bekor qilindi. Yuborilmaydi."},
    "dr.too_late": {"en": "Too late, it is already being sent.", "uz": "Kech qoldi, u allaqachon yuborilmoqda."},
    "dr.no_job": {"en": "That job is no longer available. Search again.", "uz": "Bu ish endi mavjud emas. Qayta qidiring."},
    "dr.already": {"en": "Already applied to this one.", "uz": "Bu ishga allaqachon ariza berilgan."},
    "dr.marked": {"en": "✅ Marked as applied.", "uz": "✅ Topshirildi deb belgilandi."},
    "dr.no_draft": {"en": "No draft found. Press Apply again.", "uz": "Qoralama topilmadi. Ariza ni qayta bosing."},
    "dr.need_email": {"en": "Connect your email first (⚙️ Settings → 📧 Email), then press Send again.",
                      "uz": "Avval emailingizni ulang (⚙️ Sozlamalar → 📧 Email), keyin Yuborish ni qayta bosing."},
    "dr.sending": {"en": "This one is already being sent.", "uz": "Bu ariza allaqachon yuborilmoqda."},
    "dr.send_failed": {"en": "Sending failed: {err}", "uz": "Yuborib bo‘lmadi: {err}"},
    "dr.sent": {"en": "✅ Application sent to {to}", "uz": "✅ Ariza {to} manziliga yuborildi"},
    "dr.dry": {"en": " (DRY RUN: sent to yourself)", "uz": " (SINOV REJIMI: o‘zingizga yuborildi)"},
    "dr.gone": {"en": "That profile no longer exists.", "uz": "Bu profil endi mavjud emas."},

    # ---------------------------------------------------------------- notifications (auto mode, replies)
    "job_ad": {"en": "Job ad", "uz": "E’lon"},
    "letter_word": {"en": "letter", "uz": "xat"},
    "nt.queued": {"en": "🤖 <b>Auto-apply queued</b>", "uz": "🤖 <b>Avto ariza navbatga qo‘yildi</b>"},
    "nt.when": {"en": "Not before {when} (Berlin). Sent only Mon-Fri {start}:00-{end}:00.",
                "uz": "{when} dan oldin emas (Berlin vaqti). Faqat Du-Ju {start}:00-{end}:00 yuboriladi."},
    "nt.email_text": {"en": "✉️ <b>Email text</b>", "uz": "✉️ <b>Email matni</b>"},
    "nt.sent": {"en": "✅ Auto-sent: {job}", "uz": "✅ Avtomatik yuborildi: {job}"},
    "nt.failed": {"en": "⚠️ Auto-send failed: {job}", "uz": "⚠️ Avtomatik yuborib bo‘lmadi: {job}"},
    "nt.interview": {"en": "🎉 <b>Interview invitation!</b>", "uz": "🎉 <b>Suhbatga taklif!</b>"},
    "nt.portal": {"en": "🌐 <b>Apply via the company's career portal</b> (email applications are not accepted)",
                  "uz": "🌐 <b>Kompaniyaning karyera portali orqali topshiring</b> (email orqali arizalar qabul qilinmaydi)"},
    "nt.rejected": {"en": "❌ <b>Rejection</b>", "uz": "❌ <b>Rad javobi</b>"},
    "nt.acknowledged": {"en": "📨 <b>Receipt confirmed</b>", "uz": "📨 <b>Ariza qabul qilinganini tasdiqlashdi</b>"},
    "nt.other": {"en": "✉️ <b>Employer replied</b>", "uz": "✉️ <b>Ish beruvchi javob yozdi</b>"},
    "nt.bounced": {"en": "⚠️ <b>Not delivered</b> (address doesn't exist). Auto mode won't use it again.",
                   "uz": "⚠️ <b>Yetib bormadi</b> (manzil mavjud emas). Avto rejim uni boshqa ishlatmaydi."},
    "nt.from": {"en": "From: {x}", "uz": "Kimdan: {x}"},
    "nt.to": {"en": "To: {x}", "uz": "Kimga: {x}"},
    "nt.imap_login": {"en": "📬 Reply tracking could not log in to the mailbox ({host}). Open ⚙️ Settings → 📬 Replies.",
                      "uz": "📬 Javoblarni kuzatish pochtaga kira olmadi ({host}). ⚙️ Sozlamalar → 📬 Javoblar ni oching."},

    # ---------------------------------------------------------------- website application forms (webfill)
    "wf.btn_fill": {"en": "🤖 Fill the website form", "uz": "🤖 Saytdagi formani to‘ldirish"},
    "wf.btn_portal": {"en": "🤖 Fill the portal form", "uz": "🤖 Portal formasini to‘ldirish"},
    "wf.working": {"en": "🤖 Filling the application form on the website… this takes 1–3 minutes. Nothing is sent "
                         "until you confirm.",
                   "uz": "🤖 Saytdagi ariza formasi to‘ldirilmoqda… bu 1–3 daqiqa davom etadi. Siz tasdiqlamaguningizcha "
                         "hech narsa yuborilmaydi."},
    "wf.login": {"en": "🔐 This website needs an account (login), so I can't apply there. Apply by hand with the letter and CV.",
                 "uz": "🔐 Bu saytda hisob (login) kerak, shuning uchun u yerda ariza bera olmayman. Xat va rezyume bilan o‘zingiz topshiring."},
    "wf.captcha": {"en": "🧩 This website uses a CAPTCHA, so I can't fill it. Apply by hand with the letter and CV.",
                   "uz": "🧩 Bu saytda CAPTCHA bor, shuning uchun to‘ldira olmayman. Xat va rezyume bilan o‘zingiz topshiring."},
    "wf.bot_check": {"en": "🛡 This website checks for bots (e.g. Cloudflare), so I can't open it. Apply by hand with the letter and CV.",
                     "uz": "🛡 Bu sayt botlarni tekshiradi (masalan Cloudflare), shuning uchun uni ocha olmayman. Xat va rezyume bilan o‘zingiz topshiring."},
    "wf.geo": {"en": "🌍 This website blocks our server's country. Apply by hand with the letter and CV.",
               "uz": "🌍 Bu sayt serverimiz joylashgan davlatni bloklaydi. Xat va rezyume bilan o‘zingiz topshiring."},
    "wf.no_form": {"en": "I couldn't find an application form on this page. Open it and apply by hand.",
                   "uz": "Bu sahifada ariza formasini topa olmadim. Uni ochib, o‘zingiz topshiring."},
    "wf.no_submit": {"en": "I filled what I could, but couldn't find the final send step. Open the page and finish it yourself.",
                     "uz": "Qo‘limdan kelganini to‘ldirdim, lekin yuborish tugmasini topa olmadim. Sahifani ochib, o‘zingiz yakunlang."},
    "wf.failed": {"en": "The website could not be filled. Open it and apply by hand.",
                  "uz": "Saytni to‘ldirib bo‘lmadi. Uni ochib, o‘zingiz topshiring."},
    "wf.preview": {"en": "🤖 <b>Form filled, not sent yet</b>\n{job}\n\n<b>Filled</b> ({n}):\n{filled}",
                   "uz": "🤖 <b>Forma to‘ldirildi, hali yuborilmadi</b>\n{job}\n\n<b>To‘ldirildi</b> ({n}):\n{filled}"},
    "wf.missing": {"en": "\n\n❗ <b>Still empty</b>:\n{list}", "uz": "\n\n❗ <b>Bo‘sh qoldi</b>:\n{list}"},
    "wf.unsure": {"en": "\n\n🤔 <b>Please check</b>:\n{list}", "uz": "\n\n🤔 <b>Tekshiring</b>:\n{list}"},
    "wf.ready": {"en": "\n\nCheck the screenshot, then tap ✅ Submit. The form stays ready for 30 minutes.",
                 "uz": "\n\nSkrinshotni tekshiring, keyin ✅ Yuborish ni bosing. Forma 30 daqiqa tayyor turadi."},
    "wf.cant": {"en": "\n\nRequired fields are empty, so I can't send it. Open the page and finish it yourself, or add the "
                      "answers to your note (⚙️ Settings → 📝 Note) and try again.",
                "uz": "\n\nMajburiy maydonlar bo‘sh, shuning uchun yubora olmayman. Sahifani ochib o‘zingiz yakunlang yoki "
                      "javoblarni izohga qo‘shing (⚙️ Sozlamalar → 📝 Izoh) va qayta urinib ko‘ring."},
    "wf.btn_submit": {"en": "✅ Submit", "uz": "✅ Yuborish"},
    "wf.btn_open": {"en": "🔗 Open the page", "uz": "🔗 Sahifani ochish"},
    "wf.btn_skip": {"en": "✖ Skip", "uz": "✖ O‘tkazish"},
    "wf.sending": {"en": "📤 Sending the form…", "uz": "📤 Forma yuborilmoqda…"},
    "wf.sent_ok": {"en": "✅ <b>Application sent on the website</b>\n{job}", "uz": "✅ <b>Ariza saytda yuborildi</b>\n{job}"},
    "wf.sent_unclear": {"en": "📨 <b>Sent</b>, but the website showed no clear confirmation. Check the screenshot and your "
                              "email.\n{job}",
                        "uz": "📨 <b>Yuborildi</b>, lekin sayt aniq tasdiq ko‘rsatmadi. Skrinshot va pochtangizni "
                              "tekshiring.\n{job}"},
    "wf.sent_err": {"en": "⚠️ The website showed errors and did not take the form. Open the page and finish it yourself.\n{job}",
                    "uz": "⚠️ Sayt xato ko‘rsatdi va formani qabul qilmadi. Sahifani ochib, o‘zingiz yakunlang.\n{job}"},
    "wf.expired": {"en": "This prepared form has expired. Tap 🤖 Fill the website form again.",
                   "uz": "Tayyorlangan forma muddati tugadi. 🤖 Saytdagi formani to‘ldirish ni qayta bosing."},
    "wf.skipped": {"en": "Skipped. Nothing was sent.", "uz": "O‘tkazildi. Hech narsa yuborilmadi."},
    "wf.auto_sent": {"en": "🤖 <b>Applied on the website automatically</b>\n{job}",
                     "uz": "🤖 <b>Saytda avtomatik ariza berildi</b>\n{job}"},
    "wf.auto_summary": {"en": "🤖 Website forms: {sent} sent · {wait} waiting for you · {blocked} need a manual application",
                        "uz": "🤖 Sayt formalari: {sent} ta yuborildi · {wait} ta sizni kutmoqda · {blocked} tasini qo‘lda topshirish kerak"},
    "wf.dry": {"en": "\n<i>DRY RUN: never submitted automatically.</i>", "uz": "\n<i>SINOV REJIMI: avtomatik yuborilmaydi.</i>"},
    "wf.off": {"en": "Website form filling is in a test phase and not available for this profile yet.",
               "uz": "Saytdagi formani to‘ldirish sinov bosqichida va bu profil uchun hali mavjud emas."},
    "wf.busy": {"en": "Another website form is being filled. Try again in a minute.",
                "uz": "Boshqa sayt formasi to‘ldirilmoqda. Bir daqiqadan so‘ng urinib ko‘ring."},

    # ---------------------------------------------------------------- profiles
    "prof.title": {"en": "👥 <b>Profiles</b> ({n}/{max})\n⭐ = active: a new CV, 🔎 Find jobs, email and files apply to it.",
                   "uz": "👥 <b>Profillar</b> ({n}/{max})\n⭐ = faol: yangi rezyume, 🔎 Ish topish, email va fayllar "
                         "shunga taalluqli."},
    "prof.none": {"en": "<i>No profiles yet. Send a CV or tap ➕ New profile.</i>",
                  "uz": "<i>Hali profil yo‘q. Rezyume yuboring yoki ➕ Yangi profil ni bosing.</i>"},
    "prof.btn_new": {"en": "➕ New profile", "uz": "➕ Yangi profil"},
    "prof.auto_on": {"en": "🟢 auto ON", "uz": "🟢 avto yoniq"},
    "prof.auto_off": {"en": "⚪ auto off", "uz": "⚪ avto o‘chiq"},
    "prof.today": {"en": "{today}/{limit} today", "uz": "bugun {today}/{limit}"},
    "prof.no_sender": {"en": "no email", "uz": "email yo‘q"},
    "prof.no_cv": {"en": " · ⚠️ no CV", "uz": " · ⚠️ rezyume yo‘q"},
    "prof.btn_active": {"en": "⭐ Make active", "uz": "⭐ Faol qilish"},
    "prof.btn_all": {"en": "⬅️ All profiles", "uz": "⬅️ Barcha profillar"},
    "prof.btn_settings": {"en": "⚙️ Settings", "uz": "⚙️ Sozlamalar"},
    "prof.btn_run": {"en": "⚡ Apply now", "uz": "⚡ Hozir yuborish"},
    "prof.btn_del": {"en": "🗑 Delete profile", "uz": "🗑 Profilni o‘chirish"},
    "prof.created": {"en": "✅ New profile created and set as ⭐ active.\n\n1. Send this person's CV (PDF or DOCX) now.\n"
                           "2. Connect their email (⚙️ Settings → 📧 Email).\n3. Turn on auto mode.",
                     "uz": "✅ Yangi profil yaratildi va ⭐ faol qilindi.\n\n1. Shu odamning rezyumesini (PDF yoki DOCX) "
                           "hozir yuboring.\n2. Uning emailini ulang (⚙️ Sozlamalar → 📧 Email).\n3. Avto rejimni yoqing."},
    "prof.max": {"en": "Maximum {n} profiles.", "uz": "Ko‘pi bilan {n} ta profil."},
    "prof.not_found": {"en": "Profile not found.", "uz": "Profil topilmadi."},
    "prof.now_active": {"en": "⭐ {name} is now active", "uz": "⭐ {name} endi faol"},
}

def norm(lang: Optional[str]) -> str:
    return lang if lang in LANGS else DEFAULT


def t(ui: Optional[str], key: str, /, **kw) -> str:
    """ui and key are positional-only, so a text may use {lang} or {key} as a placeholder."""
    row = T.get(key)
    if row is None:
        return key
    s = row.get(norm(ui)) or row[DEFAULT]
    return s.format(**kw) if kw else s


def of(u: Optional[dict]) -> str:
    """Interface language stored on a profile row (notifications for that profile use it)."""
    return norm((u or {}).get("ui_lang"))


def letter_label(code: str, lang: Optional[str]) -> str:
    return t(lang, "ll.de" if code == "de" else "ll.en")


def where(u: Optional[dict], lang: Optional[str]) -> str:
    """Translated version of sources.where_text."""
    import sources
    return " + ".join(f"🇩🇪 {(u or {}).get('location') or t(lang, 'loc.all_de_txt')}" if c == "de"
                      else f"🇳🇴 {t(lang, 'loc.all_no_txt')}" for c in sources.countries(u))
