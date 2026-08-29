import asyncio
import json
import os
import pandas as pd
from telethon import TelegramClient
from dotenv import load_dotenv

load_dotenv()

API_ID = int(os.getenv('TELEGRAM_API_ID', 0))
API_HASH = os.getenv('TELEGRAM_API_HASH', '')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SESSION_PATH = os.path.join(BASE_DIR, 'analytics_session')
CSV_PATH = os.path.join(BASE_DIR, 'channel_stats.csv')


def normalize_channels(channels_input):
    result = []
    if isinstance(channels_input, str):
        result.append(channels_input)
    elif isinstance(channels_input, (list, tuple)):
        for item in channels_input:
            if isinstance(item, str):
                result.append(item)
            elif isinstance(item, (list, tuple)):
                result.extend([str(x) for x in item if isinstance(x, str)])
    return result


async def fetch_channel_stats(channels_input, limit: int = 50):
    channels = normalize_channels(channels_input)

    async with TelegramClient(SESSION_PATH, API_ID, API_HASH) as client:
        all_posts = []

        for ch in channels:
            clean_username = ch.replace('https://t.me/', '').replace('@', '').strip()
            if not clean_username:
                continue

            try:
                entity = await client.get_entity(clean_username)
            except Exception as e:
                print(f"Ошибка при получении доступа к каналу '{clean_username}': {e}")
                continue

            async for message in client.iter_messages(entity, limit=limit):
                if not message.text and not message.media:
                    continue

                views = message.views or 0
                forwards = message.forwards or 0

                reactions_count = 0
                reactions_detail = {}
                if message.reactions and message.reactions.results:
                    for r in message.reactions.results:
                        reactions_count += r.count
                        emoji = getattr(r.reaction, 'emoticon', None)
                        if emoji:
                            reactions_detail[emoji] = r.count

                replies_count = 0
                if message.replies:
                    replies_count = message.replies.replies or 0

                total_interactions = reactions_count + replies_count + forwards
                err = (total_interactions / views * 100) if views > 0 else 0
                virality = (forwards / views * 100) if views > 0 else 0

                all_posts.append({
                    'channel': clean_username,
                    'id': message.id,
                    'date': message.date.strftime('%Y-%m-%d %H:%M:%S'),
                    'views': views,
                    'reactions': reactions_count,
                    'reactions_detail': json.dumps(reactions_detail, ensure_ascii=False),
                    'comments': replies_count,
                    'forwards': forwards,
                    'err': round(err, 2),
                    'virality': round(virality, 2),
                    'text_preview': (message.text[:40] + '...') if message.text else '[Медиа]'
                })

        df = pd.DataFrame(all_posts)
        df.to_csv(CSV_PATH, index=False)
        return df


if __name__ == '__main__':
    # Для автономного запуска через `python src/collector.py`
    df = asyncio.run(fetch_channel_stats(['telegram', 'durov'], limit=50))
    print("Успешно созданы колонки:", df.columns.tolist())