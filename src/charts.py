import os
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

sns.set_theme(style="darkgrid")


def generate_charts(df, output_dir="temp_charts"):
    os.makedirs(output_dir, exist_ok=True)
    chart_paths = []

    # График динамики ERR
    df_err = df.copy()
    df_err['date'] = pd.to_datetime(df_err['date'])
    df_err = df_err.sort_values('date')

    fig, ax = plt.subplots(figsize=(10, 5))
    sns.lineplot(data=df_err, x='date', y='err', hue='channel', marker='o', ax=ax)

    ax.set_title("Динамика вовлеченности (ERR %)", fontsize=14, pad=10)
    ax.set_xlabel("Дата", fontsize=11)
    ax.set_ylabel("ERR (%)", fontsize=11)

    fig.autofmt_xdate(rotation=30)
    plt.tight_layout()

    err_path = os.path.join(output_dir, "err_chart.png")
    fig.savefig(err_path, dpi=200)
    plt.close(fig)
    chart_paths.append(err_path)

    return chart_paths