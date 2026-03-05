import os
import logging
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    ApplicationBuilder, CommandHandler, ContextTypes
)
from parser import get_top_posts
from storage import load_data, save_data

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
YOUR_USER_ID = int(os.getenv("YOUR_USER_ID"))

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)


def format_post(i: int, post: dict) -> str:
    views_str = f"{post['views']:,}".replace(",", " ")
    text = post["text"]
    if len(text) > 350:
        text = text[:350] + "..."
    medals = {1: "🥇", 2: "🥈", 3: "🥉"}
    medal = medals.get(i, f"#{i}")
    return (
        f"{medal} *{post['channel_title']}*\n"
        f"👁 {views_str} просмотров\n\n"
        f"{text}\n\n"
        f"[📲 Читать в Telegram]({post['url']})"
    )


async def send_digest(context):
    app = context.application
    data = load_data()
    if not data["channels"]:
        return
    try:
        await app.bot.send_message(YOUR_USER_ID, "📨 *Твой дайджест готов!*", parse_mode="Markdown")
        posts = get_top_posts(data["channels"], hours=data.get("hours", 24), top_n=data.get("top_count", 5))
        if not posts:
            await app.bot.send_message(YOUR_USER_ID, "😔 Постов за период не найдено.")
            return
        for i, post in enumerate(posts, 1):
            await app.bot.send_message(
                YOUR_USER_ID,
                format_post(i, post),
                parse_mode="Markdown",
                disable_web_page_preview=False
            )
    except Exception as e:
        print(f"Ошибка дайджеста: {e}")


async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 *Привет! Я твой новостной бот.*\n\n"
        "📋 *Команды:*\n"
        "/add @channel — добавить канал\n"
        "/remove @channel — убрать канал\n"
        "/list — мои каналы\n"
        "/top — получить топ прямо сейчас\n"
        "/schedule 09:00 — авторассылка каждый день\n"
        "/settings — настройки\n"
        "/help — справка",
        parse_mode="Markdown"
    )


async def add_channel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        await update.message.reply_text("Укажи канал: /add @channelname")
        return
    channel = ctx.args[0]
    if not channel.startswith("@"):
        channel = "@" + channel
    data = load_data()
    if channel in data["channels"]:
        await update.message.reply_text(f"Канал {channel} уже есть в списке ✅")
        return
    data["channels"].append(channel)
    save_data(data)
    await update.message.reply_text(f"✅ Добавлен: *{channel}*", parse_mode="Markdown")


async def remove_channel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        await update.message.reply_text("Укажи канал: /remove @channelname")
        return
    channel = ctx.args[0]
    if not channel.startswith("@"):
        channel = "@" + channel
    data = load_data()
    if channel not in data["channels"]:
        await update.message.reply_text("Канал не найден в списке")
        return
    data["channels"].remove(channel)
    save_data(data)
    await update.message.reply_text(f"❌ Удалён: *{channel}*", parse_mode="Markdown")


async def list_channels(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    if not data["channels"]:
        await update.message.reply_text("Список пуст.\nДобавь каналы: /add @channelname")
        return
    text = "📋 *Твои каналы:*\n" + "\n".join(f"• {c}" for c in data["channels"])
    text += f"\n\nПериод: {data.get('hours', 24)}ч | Топ: {data.get('top_count', 5)} постов"
    await update.message.reply_text(text, parse_mode="Markdown")


async def get_top(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    if not data["channels"]:
        await update.message.reply_text("Сначала добавь каналы:\n/add @channelname")
        return
    msg = await update.message.reply_text("⏳ Собираю топ постов, подожди...")
    posts = get_top_posts(data["channels"], hours=data.get("hours", 24), top_n=data.get("top_count", 5))
    await msg.delete()
    if not posts:
        await update.message.reply_text("😔 Постов за выбранный период не найдено.")
        return
    await update.message.reply_text(
        f"🏆 *Топ {len(posts)} постов за {data.get('hours', 24)} часов:*",
        parse_mode="Markdown"
    )
    for i, post in enumerate(posts, 1):
        await update.message.reply_text(
            format_post(i, post),
            parse_mode="Markdown",
            disable_web_page_preview=False
        )


async def settings(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    if ctx.args:
        try:
            hours = int(ctx.args[0])
            top_n = int(ctx.args[1]) if len(ctx.args) > 1 else data["top_count"]
            data["hours"] = max(1, min(168, hours))
            data["top_count"] = max(1, min(20, top_n))
            save_data(data)
            await update.message.reply_text(
                f"✅ Обновлено:\n🕒 Период: {data['hours']} часов\n🔢 Топ постов: {data['top_count']}"
            )
        except:
            await update.message.reply_text("Формат: /settings <часов> <кол-во постов>\nПример: /settings 24 10")
    else:
        schedule = data.get("schedule_time") or "не задано"
        await update.message.reply_text(
            f"⚙️ *Настройки:*\n"
            f"🕒 Период: {data.get('hours', 24)} часов\n"
            f"🔢 Топ постов: {data.get('top_count', 5)}\n"
            f"📅 Расписание: {schedule}\n\n"
            f"Изменить: /settings 48 10\nРасписание: /schedule 09:00",
            parse_mode="Markdown"
        )


async def set_schedule(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        await update.message.reply_text("Укажи время: /schedule 09:00\nОтключить: /schedule off")
        return
    time_str = ctx.args[0].strip()
    if time_str.lower() == "off":
        ctx.job_queue.scheduler.remove_all_jobs()
        data = load_data()
        data["schedule_time"] = None
        save_data(data)
        await update.message.reply_text("⏹ Авторассылка отключена")
        return
    try:
        hour, minute = map(int, time_str.split(":"))
        assert 0 <= hour <= 23 and 0 <= minute <= 59
    except:
        await update.message.reply_text("Неверный формат времени. Пример: /schedule 09:00")
        return

    ctx.job_queue.run_daily(
        send_digest,
        time=__import__("datetime").time(hour=hour, minute=minute),
        name="daily_digest"
    )

    # Удалим старые задачи с тем же именем (кроме только что добавленной)
    jobs = ctx.job_queue.get_jobs_by_name("daily_digest")
    for job in jobs[:-1]:
        job.schedule_removal()

    data = load_data()
    data["schedule_time"] = time_str
    save_data(data)
    await update.message.reply_text(
        f"✅ Дайджест будет приходить каждый день в *{time_str}* (МСК)",
        parse_mode="Markdown"
    )


async def help_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 *Справка:*\n\n"
        "/add @channel — добавить канал\n"
        "/remove @channel — убрать канал\n"
        "/list — список каналов\n"
        "/top — получить топ прямо сейчас\n"
        "/schedule 09:00 — авторассылка каждый день в 09:00\n"
        "/schedule off — отключить авторассылку\n"
        "/settings — показать настройки\n"
        "/settings 24 5 — период 24ч, топ 5 постов\n\n"
        "⚠️ *Работает только с публичными каналами!*",
        parse_mode="Markdown"
    )


async def post_init(app):
    data = load_data()
    if data.get("schedule_time"):
        try:
            hour, minute = map(int, data["schedule_time"].split(":"))
            app.job_queue.run_daily(
                send_digest,
                time=__import__("datetime").time(hour=hour, minute=minute),
                name="daily_digest"
            )
            print(f"📅 Расписание восстановлено: {data['schedule_time']}")
        except Exception as e:
            print(f"Ошибка восстановления расписания: {e}")


def main():
    app = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("add", add_channel))
    app.add_handler(CommandHandler("remove", remove_channel))
    app.add_handler(CommandHandler("list", list_channels))
    app.add_handler(CommandHandler("top", get_top))
    app.add_handler(CommandHandler("settings", settings))
    app.add_handler(CommandHandler("schedule", set_schedule))
    app.add_handler(CommandHandler("help", help_cmd))

    print("🤖 Бот запущен! Нажми Ctrl+C для остановки.")
    app.run_polling()


if __name__ == "__main__":
    main()
