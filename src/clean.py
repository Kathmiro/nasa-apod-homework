"""Очистка NASA APOD за первое полугодие 2025 года. Код подготовлен с помощью ChatGPT."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data/raw/apod_2025_h1_20261217T161115_158439Z.csv"
OUTPUT_DIR = ROOT / "data/processed"
COLUMNS = ["date", "title", "media_type", "permalink", "post_id"]
CRITICAL = ["post_id", "date", "media_type"]
FORMATS = {"image", "video", "iframe"}
START, END = "2025-01-01", "2025-06-30"


def read_raw(path):
    frame = pd.read_csv(path, dtype="string", keep_default_na=False, encoding="utf-8")
    if set(frame.columns) != set(COLUMNS):
        raise ValueError(f"Входной CSV должен содержать поля {COLUMNS}.")
    return frame[COLUMNS]


def diagnose(frame):
    missing = {column: int(frame[column].str.strip().eq("").sum()) for column in COLUMNS}
    keys = frame["post_id"].str.strip()
    return {
        "raw_rows": len(frame),
        "raw_missing_by_column": missing,
        "raw_exact_duplicates": int(frame.duplicated().sum()),
        "raw_repeated_post_ids": int(keys[keys.ne("")].duplicated().sum()),
    }


def record_rule(journal, field, rule, before, after, reason, possible_loss):
    journal.append({
        "field": field, "rule": rule, "reason": reason,
        "rows_before": before, "rows_after": after, "rows_removed": before - after,
        "possible_loss": possible_loss,
    })


def drop_exact_copies(frame, journal):
    result = frame.drop_duplicates(keep="first").copy()
    record_rule(journal, "все поля", "Удалить только полностью совпадающие копии",
                len(frame), len(result), "Совпадают все пять исходных значений.",
                "Повтор одинаковой строки. Отличающиеся версии сохранены для проверки ключа.")
    return result


def normalize_fields(frame, journal):
    result = frame.copy()
    for column in COLUMNS:
        result[column] = result[column].str.strip().replace("", pd.NA)
    result["media_type"] = result["media_type"].str.lower()
    record_rule(journal, "все поля", "Убрать внешние пробелы, пометить пустые поля, нормализовать регистр формата",
                len(frame), len(result), "Пробелы по краям и регистр кода формата не меняют его смысл.",
                "Внешние пробелы и исходный регистр media_type. Сырой снимок хранит исходный вид.")
    return result


def convert_types(frame, journal):
    result = frame.copy()
    date_text = result["date"]
    assert date_text.str.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", na=False).all(), (
        "Дата отсутствует или записана не в формате YYYY-MM-DD."
    )
    result["date"] = pd.to_datetime(date_text, format="%Y-%m-%d", errors="raise")
    assert result["post_id"].str.fullmatch(r"[1-9][0-9]*", na=False).all(), (
        "Идентификатор должен быть положительным целым числом."
    )
    result["post_id"] = result["post_id"].astype("Int64")
    record_rule(journal, "date, post_id", "Привести дату к календарной дате, ID к целому числу",
                len(frame), len(result), "Даты можно сравнивать, а идентификаторы проверять на уникальность.",
                "Ошибочная дата или ID останавливают запуск. Строки молча не пропускаются.")
    return result


def validate_records(frame, journal):
    assert not frame.empty, "Обработанный снимок пуст."
    missing_fields = frame[CRITICAL].isna().any()
    assert not missing_fields.any(), f"Пропуски в полях {missing_fields[missing_fields].index.tolist()}."
    repeated = frame.loc[frame["post_id"].duplicated(keep=False), "post_id"].unique().tolist()
    assert not repeated, f"Различающиеся записи с одинаковым post_id: {repeated[:10]}."
    assert frame["date"].between(pd.Timestamp(START), pd.Timestamp(END)).all(), (
        "Даты записей должны попадать в период сбора."
    )
    unexpected = sorted(set(frame["media_type"]) - FORMATS)
    assert not unexpected, f"Проверьте новые категории NASA APOD: {unexpected}."
    links = frame["permalink"].dropna()
    assert links.str.fullmatch(r"https://science\.nasa\.gov/[^\s]+").all(), (
        "Заполненная ссылка должна вести на NASA Science по HTTPS."
    )
    record_rule(journal, "post_id, date, media_type, permalink, title", "Проверить правила по полям",
                len(frame), len(frame), "Ключ должен быть уникальным. Для анализа важны валидные дата и формат.",
                "Нет удалений. Редкий iframe и пропуски в необязательных title/permalink сохраняются.")
    return frame


def add_month(frame, journal):
    result = frame.assign(month=frame["date"].dt.strftime("%Y-%m").astype("string"))
    record_rule(journal, "date, month", "Получить календарный месяц публикации",
                len(frame), len(result), "Доли форматов будут рассчитаны по месяцам.",
                "Дата остаётся в отдельном столбце.")
    return result


def clean_data(raw):
    journal = []
    clean = (
        raw.pipe(drop_exact_copies, journal)
        .pipe(normalize_fields, journal)
        .pipe(convert_types, journal)
        .pipe(validate_records, journal)
        .pipe(add_month, journal)
    )
    return clean, pd.DataFrame(journal)


def write_outputs(clean, journal, report, output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_dir) as temporary:
        root = Path(temporary)
        csv_options = {"index": False, "encoding": "utf-8", "lineterminator": "\n"}
        clean.to_csv(root / "apod_clean.csv", date_format="%Y-%m-%d", **csv_options)
        journal.to_csv(root / "cleaning_journal.csv", **csv_options)
        (root / "quality_report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8", newline="\n",
        )
        for path in root.iterdir():
            path.replace(output_dir / path.name)


def main():
    parser = argparse.ArgumentParser(description="Очистка снимка NASA APOD за январь–июнь 2025 года.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Путь к сырому CSV.")
    args = parser.parse_args()
    raw = read_raw(args.input)
    report = diagnose(raw)
    clean, journal = clean_data(raw)
    present_dates = pd.DatetimeIndex(clean["date"])
    report.update({
        "input_file": args.input.name,
        "clean_rows": len(clean),
        "removed_rows": len(raw) - len(clean),
        "post_id_unique": bool(clean["post_id"].is_unique),
        "first_date": clean["date"].min().date().isoformat(),
        "last_date": clean["date"].max().date().isoformat(),
        "missing_calendar_dates": pd.date_range(START, END).difference(present_dates).strftime("%Y-%m-%d").tolist(),
        "media_types": {name: int(count) for name, count in clean["media_type"].value_counts().sort_index().items()},
        "validation": "passed",
    })
    write_outputs(clean, journal, report, OUTPUT_DIR)
    print(f"Проверки пройдены. Строк до очистки: {len(raw)}. После очистки: {len(clean)}.")


if __name__ == "__main__":
    main()
