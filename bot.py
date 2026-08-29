import asyncio
import json
import os
from collections import Counter
import pandas as pd
from dotenv import load_dotenv

# 1. Загрузка переменных окружения из .env
load_dotenv()

BOT_TOKEN = os.getenv('BOT_TOKEN')

if not BOT_TOKEN:
    raise ValueError("ОШИБКА: BOT_TOKEN не найден! Проверьте файл .env в корне проекта.")

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import FSInputFile, Message

from src.charts import generate_charts
from src.collector import fetch_channel_stats

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


def clean_emoji(text: str) -> str:
    """Удаляет невидимые вариативные селекторы Unicode для корректной отрисовки эмодзи."""
    return text.replace('\ufe0f', '').strip()


def format_emoji_stats(df: pd.DataFrame) -> str:
    """Формирует текстовый блок со статистикой всех реакций по каждому каналу."""
    channels = df['channel'].unique()
    text_blocks = []

    for channel in channels:
        ch_df = df[df['channel'] == channel]
        emoji_counter = Counter()

        for _, row in ch_df.iterrows():
            try:
                rec = json.loads(row['reactions_detail'])
                for em, cnt in rec.items():
                    cleaned = clean_emoji(em)
                    if cleaned:
                        emoji_counter[cleaned] += cnt
            except Exception:
                continue

        if emoji_counter:
            # Сортируем эмодзи по убыванию популярности
            sorted_emojis = emoji_counter.most_common()
            emoji_str = "  ".join([f"{em} <b>{cnt:,}</b>" for em, cnt in sorted_emojis])
            text_blocks.append(f"📢 <b>@{channel}</b>:\n{emoji_str}")
        else:
            text_blocks.append(f"📢 <b>@{channel}</b>: Реакций не найдено")

    return "\n\n".join(text_blocks)


@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "👋 <b>Привет! Я бот для аналитики и сравнения Telegram-каналов.</b>\n\n"
        "Отправь мне юзернеймы или ссылки на каналы (1 или 2 канала через пробел).\n\n"
        "<b>Примеры:</b>\n"
        "• <code>telegram</code>\n"
        "• <code>@telegram @durov</code>\n"
        "• <code>https://t.me/telegram https://t.me/durov</code>",
        parse_mode="HTML"
    )


@dp.message(F.text)
async def analyze_channels(message: Message):
    raw_channels = message.text.strip().split()
    channels = [c for c in raw_channels if c.startswith('@') or 't.me/' in c or c.isalnum()]

    if not channels:
        await message.answer("❌ Не удалось распознать юзернеймы каналов. Попробуйте ещё раз.")
        return

    # Ограничиваем максимальное количество каналов для сравнения
    channels = channels[:2]

    status_msg = await message.answer(
        f"⏳ Собираю аналитику по каналам: <code>{', '.join(channels)}</code>...\nЭто может занять 10-15 секунд.",
        parse_mode="HTML"
    )

    try:
        # 1. Сбор данных
        df = await fetch_channel_stats(channels, limit=50)

        if df.empty:
            await status_msg.edit_text("❌ Не удалось получить данные по указанным каналам.")
            return

        await status_msg.edit_text("📊 Формирую отчёт и график...")

        # 2. Общая статистика каналов
        summary_text = "⚔️ <b>Результаты анализа:</b>\n\n"
        grouped = df.groupby('channel')

        for ch_name, group in grouped:
            avg_err = group['err'].mean()
            avg_views = int(group['views'].mean())
            total_forwards = group['forwards'].sum()
            total_comments = group['comments'].sum()

            summary_text += (
                f"🔹 <b>Канал @{ch_name}</b>\n"
                f"• Средний ERR: <b>{avg_err:.2f}%</b>\n"
                f"• Средний охват: <b>{avg_views:,}</b>\n"
                f"• Всего репостов: <b>{total_forwards:,}</b>\n"
                f"• Всего комментариев: <b>{total_comments:,}</b>\n\n"
            )

        # 3. Добавляем блок реакций
        emoji_stats_text = format_emoji_stats(df)
        summary_text += f"🎭 <b>Популярность эмодзи-реакций:</b>\n{emoji_stats_text}"

        # 4. Генерация графика ERR
        chart_paths = generate_charts(df)

        # 5. Отправка отчета с графиком
        if chart_paths and os.path.exists(chart_paths[0]):
            photo = FSInputFile(chart_paths[0])
            await message.answer_photo(photo=photo, caption=summary_text, parse_mode="HTML")
            os.remove(chart_paths[0])  # Очищаем временный график
        else:
            await message.answer(summary_text, parse_mode="HTML")

        # 6. Отправка CSV-файла
        csv_path = os.path.join(os.path.dirname(__file__), 'src', 'channel_stats.csv')
        if os.path.exists(csv_path):
            doc = FSInputFile(csv_path, filename="telegram_analytics.csv")
            await message.answer_document(doc, caption="📁 Полный отчёт в формате CSV")

        await status_msg.delete()

    except Exception as e:
        await status_msg.edit_text(f"❌ Произошла ошибка при сборе данных: <code>{e}</code>", parse_mode="HTML")


async def main():
    print("🤖 Бот успешно запущен!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())