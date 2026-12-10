from datetime import time as dtime
from telegram.ext import (Application, CommandHandler, MessageHandler,
                          CallbackQueryHandler, filters)

import handlers as h
import videx_bot
import autopilot
import replies
import sources
from config import (TELEGRAM_TOKEN, SCAN_INTERVAL_S, SEND_INTERVAL_S, DIGEST_HOUR, TZ,
                    REPLY_CHECK_INTERVAL_S, NAV_SYNC_INTERVAL_S, WEBAPP_ON, WEBAPP_URL, log)


async def post_init(app):
    await h.setup_bot(app)
    if WEBAPP_ON:                                    # VIDEX mini app (needs a public HTTPS WEBAPP_URL)
        import videx_web
        await videx_web.start(app)
    else:
        log.info("[videx-app] off: WEBAPP_URL is %s", "not set" if not WEBAPP_URL else "not an https:// URL")


async def post_shutdown(app):
    import webfill
    await webfill.shutdown()                         # browser used for website application forms
    if WEBAPP_ON:
        import videx_web
        await videx_web.stop(app)


def main():
    app = (Application.builder().token(TELEGRAM_TOKEN)
        .concurrent_updates(True)
        .connect_timeout(20).read_timeout(30).write_timeout(30).pool_timeout(30)
        .get_updates_connect_timeout(20).get_updates_read_timeout(40)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build())

    # ---- commands
    app.add_handler(CommandHandler("start", h.start))
    app.add_handler(CommandHandler("profile", h.profile_cmd))
    app.add_handler(CommandHandler("location", h.location_cmd))
    app.add_handler(CommandHandler("search", h.search_cmd))
    app.add_handler(CommandHandler("note", h.note_cmd))
    app.add_handler(CommandHandler("auto", h.auto_cmd))
    app.add_handler(CommandHandler("history", h.history_cmd))
    app.add_handler(CommandHandler("delete", h.delete_cmd))
    app.add_handler(CommandHandler("sender", h.sender_cmd))
    app.add_handler(CommandHandler("stats", h.stats_cmd))
    app.add_handler(CommandHandler("admin", h.admin_cmd))
    app.add_handler(CommandHandler("sheet", h.sheet_cmd))# main.py
    app.add_handler(CommandHandler("run", h.run_cmd))
    app.add_handler(CommandHandler("replies", h.replies_cmd))
    app.add_handler(CommandHandler("files", h.files_cmd))
    app.add_handler(CommandHandler("profiles", h.profiles_cmd))
    app.add_handler(CommandHandler("language", h.language_cmd))
    app.add_handler(CommandHandler("videx", videx_bot.videx_cmd))
    app.add_handler(CallbackQueryHandler(videx_bot.on_videx, pattern=r"^vx:"))
    import expatrio_bot
    app.add_handler(CommandHandler("expatrio", expatrio_bot.expatrio_cmd))   # blocked account copy-paste guide
    app.add_handler(CallbackQueryHandler(expatrio_bot.on_expatrio, pattern=r"^ex:"))
    app.add_handler(CallbackQueryHandler(h.on_lang, pattern=r"^lang:"))
    app.add_handler(CallbackQueryHandler(h.on_profiles, pattern=r"^prof:"))
    app.add_handler(CallbackQueryHandler(h.on_files, pattern=r"^files:"))
    app.add_handler(CallbackQueryHandler(h.on_replies, pattern=r"^replies:"))
    app.add_handler(CallbackQueryHandler(h.on_run, pattern=r"^run:"))
    app.add_handler(CallbackQueryHandler(h.on_nav, pattern=r"^(nav|ui):"))
    app.add_handler(CallbackQueryHandler(h.on_sender, pattern=r"^snd:"))
    import webfill_bot
    app.add_handler(CallbackQueryHandler(webfill_bot.on_webfill, pattern=r"^wf(go|ok|no):"))
    app.add_handler(CommandHandler("webtest", webfill_bot.webtest_cmd))   # pilot: try N website forms, preview only

    # ---- buttons: every handler has its own pattern, so none of them swallows another's callbacks
    app.add_handler(CallbackQueryHandler(h.on_menu, pattern=r"^menu:"))
    app.add_handler(CallbackQueryHandler(h.on_location_pick, pattern=r"^loc:"))
    app.add_handler(CallbackQueryHandler(h.on_auto_set, pattern=r"^autoset:"))
    app.add_handler(CallbackQueryHandler(h.on_admin_button, pattern=r"^adm:"))
    app.add_handler(CallbackQueryHandler(
        h.on_button, pattern=r"^(apply|skip|send|regen|cancel|done|autoconsent|delete):"))

    # ---- /videx auto-fill takes photos/files first while it is collecting (group -1, stops the CV handlers)
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.ALL, videx_bot.on_media), group=-1)
    # ---- CV upload
    app.add_handler(MessageHandler(filters.Document.ALL, h.on_document))
    app.add_handler(MessageHandler(filters.PHOTO, h.on_photo))
    # free text is only used as an answer to an open /videx question (ignored otherwise)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, videx_bot.on_text))
    app.add_error_handler(h.on_error)

    # ---- scheduled jobs
    app.job_queue.run_repeating(autopilot.scan_all, interval=SCAN_INTERVAL_S, first=60, name="scan_all")
    app.job_queue.run_repeating(autopilot.send_due, interval=SEND_INTERVAL_S, first=30, name="send_due")
    app.job_queue.run_repeating(replies.check_all, interval=REPLY_CHECK_INTERVAL_S, first=120,
                                name="check_replies")
    app.job_queue.run_repeating(sources.nav_sync, interval=NAV_SYNC_INTERVAL_S, first=90, name="nav_sync")
    app.job_queue.run_daily(autopilot.daily_digest, time=dtime(DIGEST_HOUR, 0, tzinfo=TZ), name="digest")

    log.info("Bot started, polling...")
    app.run_polling(bootstrap_retries=-1)   


if __name__ == "__main__":
    main()