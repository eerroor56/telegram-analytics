import json
import os
import pandas as pd
import plotly.express as px
import streamlit as st

from src.collector import fetch_channel_stats, CSV_PATH

st.set_page_config(page_title="Telegram Comparison Dashboard", layout="wide")

# --- Локализация RU / EN ---
TRANSLATIONS = {
    'RU': {
        'title': "⚔️ Сравнение Telegram-каналов",
        'settings': "⚙️ Настройки сбора",
        'channel_1': "Канал 1 (Username / Ссылка):",
        'channel_2': "Канал 2 (Username / Ссылка, опционально):",
        'limit_label': "Постов на канал:",
        'btn_collect': "🚀 Собрать и сравнить",
        'date_filter': "📅 Фильтр по дате публикации",
        'summary_title': "📊 Сравнительная сводка",
        'avg_err': "Средний ERR (%)",
        'avg_views': "Средний охват",
        'total_forwards': "Всего репостов",
        'total_comments': "Всего комментариев",
        'err_chart_title': "Динамика ERR (%) по постам",
        'scatter_title': "Просмотры vs Реакции (Размер = Репосты)",
        'emoji_chart_title': "📊 Топ эмодзи по каналам",
        'top_posts_title': "🏆 Топ постов по вовлеченности (ERR)",
        'err_label': "ERR (%)",
        'date_label': "Дата",
        'views_label': "Просмотры",
        'reactions_label': "Реакции",
        'forwards_label': "Репосты",
        'comments_label': "Комментарии",
        'preview_label': "Текст поста",
        'channel_label': "Канал",
        'no_data': "👈 Введите хотя бы один канал и нажмите **«Собрать и сравнить»**."
    },
    'EN': {
        'title': "⚔️ Telegram Channels Comparison",
        'settings': "⚙️ Data Settings",
        'channel_1': "Channel 1 (Username / Link):",
        'channel_2': "Channel 2 (Username / Link, optional):",
        'limit_label': "Posts per channel:",
        'btn_collect': "🚀 Fetch & Compare",
        'date_filter': "📅 Filter by Date",
        'summary_title': "📊 Comparison Summary",
        'avg_err': "Average ERR (%)",
        'avg_views': "Average Reach",
        'total_forwards': "Total Shares",
        'total_comments': "Total Comments",
        'err_chart_title': "ERR (%) Dynamics by Posts",
        'scatter_title': "Views vs Reactions (Size = Shares)",
        'emoji_chart_title': "📊 Top Emoji Reactions by Channel",
        'top_posts_title': "🏆 Top Posts by Engagement (ERR)",
        'err_label': "ERR (%)",
        'date_label': "Date",
        'views_label': "Views",
        'reactions_label': "Reactions",
        'forwards_label': "Shares",
        'comments_label': "Comments",
        'preview_label': "Post Preview",
        'channel_label': "Channel",
        'no_data': "👈 Enter at least one channel and click **'Fetch & Compare'**."
    }
}

# --- Язык ---
st.sidebar.header("🌐 Настройки / Settings")
lang = st.sidebar.selectbox("Language / Язык", options=['RU', 'EN'])
t = TRANSLATIONS[lang]

st.title(t['title'])

# --- Ввод каналов ---
st.sidebar.markdown("---")
st.sidebar.header(t['settings'])
ch1 = st.sidebar.text_input(t['channel_1'], value="telegram")
ch2 = st.sidebar.text_input(t['channel_2'], value="durov")
posts_limit = st.sidebar.slider(t['limit_label'], min_value=10, max_value=200, value=50, step=10)
btn_collect = st.sidebar.button(t['btn_collect'], use_container_width=True)

if btn_collect:
    channels_to_fetch = [c.strip() for c in [ch1, ch2] if c.strip()]
    if not channels_to_fetch:
        st.sidebar.error("Enter at least one channel!")
    else:
        with st.spinner("Fetching data for channels..."):
            try:
                df = fetch_channel_stats(channels_to_fetch, limit=posts_limit)
                st.success("Updated successfully!")
                st.rerun()
            except Exception as e:
                st.error(f"Error: {e}")

# --- Отрисовка Дашборда ---
if os.path.exists(CSV_PATH):
    df = pd.read_csv(CSV_PATH)
    if 'channel' not in df.columns:
        st.info("Устаревший формат CSV. Нажмите **«Собрать и сравнить»**, чтобы обновить данные.")
    else:
        df['date'] = pd.to_datetime(df['date'])

        # Фильтр дат
        st.sidebar.markdown("---")
        min_d, max_d = df['date'].min().date(), df['date'].max().date()
        date_range = st.sidebar.date_input(t['date_filter'], value=(min_d, max_d), min_value=min_d, max_value=max_d)

        if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
            s_d, e_d = date_range
            df_filtered = df[(df['date'].dt.date >= s_d) & (df['date'].dt.date <= e_d)].copy()
        else:
            df_filtered = df.copy()

        if not df_filtered.empty:
            # 1. Сравнительная сводная таблица метрик
            st.subheader(t['summary_title'])
            summary = df_filtered.groupby('channel').agg(
                **{
                    t['avg_err']: ('err', 'mean'),
                    t['avg_views']: ('views', 'mean'),
                    t['total_forwards']: ('forwards', 'sum'),
                    t['total_comments']: ('comments', 'sum'),
                    t['reactions_label']: ('reactions', 'sum')
                }
            ).round(2).reset_index()

            st.dataframe(summary, use_container_width=True)

            st.markdown("---")

            # 2. График динамики ERR
            fig_err = px.line(
                df_filtered,
                x='date',
                y='err',
                color='channel',
                title=t['err_chart_title'],
                labels={'err': t['err_label'], 'date': t['date_label'], 'channel': t['channel_label']}
            )
            fig_err.update_traces(
                hovertemplate=(
                    f"<b>{t['channel_label']}:</b> %{{fullData.name}}<br>"
                    f"<b>{t['date_label']}:</b> %{{x}}<br>"
                    f"<b>{t['err_label']}:</b> %{{y:.2f}}%<br>"
                    "<extra></extra>"
                )
            )
            st.plotly_chart(fig_err, use_container_width=True)

            # 3. Scatter plot
            fig_scatter = px.scatter(
                df_filtered,
                x='views',
                y='reactions',
                size='forwards',
                color='channel',
                title=t['scatter_title'],
                labels={
                    'views': t['views_label'],
                    'reactions': t['reactions_label'],
                    'channel': t['channel_label']
                }
            )
            fig_scatter.update_traces(
                customdata=df_filtered[['text_preview', 'forwards', 'err']].values,
                hovertemplate=(
                    f"<b>{t['channel_label']}:</b> %{{fullData.name}}<br>"
                    f"<b>{t['views_label']}:</b> %{{x:,}}<br>"
                    f"<b>{t['reactions_label']}:</b> %{{y:,}}<br>"
                    f"<b>{t['forwards_label']}:</b> %{{customdata[1]}}<br>"
                    f"<b>{t['err_label']}:</b> %{{customdata[2]:.2f}}%<br>"
                    f"<b>{t['preview_label']}:</b> %{{customdata[0]}}"
                    "<extra></extra>"
                )
            )
            st.plotly_chart(fig_scatter, use_container_width=True)

            # 4. Сравнение эмодзи по каналам
            if 'reactions_detail' in df_filtered.columns:
                st.subheader(t['emoji_chart_title'])
                emoji_rows = []
                for _, row in df_filtered.iterrows():
                    try:
                        rec = json.loads(row['reactions_detail'])
                        for em, cnt in rec.items():
                            emoji_rows.append({'channel': row['channel'], 'emoji': em, 'count': cnt})
                    except Exception:
                        continue

                if emoji_rows:
                    df_emoji = pd.DataFrame(emoji_rows)
                    df_emoji_grouped = df_emoji.groupby(['channel', 'emoji'])['count'].sum().reset_index()
                    top_emojis = df_emoji_grouped.groupby('emoji')['count'].sum().nlargest(10).index
                    df_emoji_filtered = df_emoji_grouped[df_emoji_grouped['emoji'].isin(top_emojis)]

                    fig_emoji = px.bar(
                        df_emoji_filtered,
                        x='emoji',
                        y='count',
                        color='channel',
                        barmode='group',
                        labels={'emoji': 'Эмодзи', 'count': 'Количество', 'channel': t['channel_label']}
                    )
                    st.plotly_chart(fig_emoji, use_container_width=True)

            # 5. Топ-10 постов
            st.subheader(t['top_posts_title'])
            top_posts = df_filtered.sort_values(by='err', ascending=False).head(10)
            st.dataframe(
                top_posts[['channel', 'id', 'date', 'err', 'views', 'reactions', 'forwards', 'text_preview']].rename(columns={
                    'channel': t['channel_label'],
                    'date': t['date_label'],
                    'err': t['err_label'],
                    'views': t['views_label'],
                    'reactions': t['reactions_label'],
                    'forwards': t['forwards_label'],
                    'text_preview': t['preview_label']
                }),
                use_container_width=True
            )
else:
    st.info(t['no_data'])