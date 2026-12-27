"""Сводит очищенный CSV ДЗ 3 к долям по месяцам. Код подготовлен с помощью ChatGPT."""

from pathlib import Path

import pandas as pd

WEB_DIR = Path(__file__).resolve().parent
SOURCE = WEB_DIR.parent / "data/processed/apod_clean.csv"
OUTPUT = WEB_DIR / "data/apod_monthly_formats.csv"


def main():
    clean = pd.read_csv(SOURCE, usecols=["month", "media_type"], dtype="string")
    counts = (
        clean.groupby(["month", "media_type"]).size()
        .unstack(fill_value=0)
        .sort_index()
    )
    monthly_total = counts.sum(axis=1)
    summary = counts.stack().rename("publication_count").reset_index()
    summary["month_total"] = summary["month"].map(monthly_total)
    summary["share_pct"] = 100 * summary["publication_count"] / summary["month_total"]
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(OUTPUT, index=False, float_format="%.8f", lineterminator="\n")
    print(f"Готово: {len(clean)} публикаций, {len(summary)} строк для графика.")


if __name__ == "__main__":
    main()
