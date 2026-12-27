"""Настройки графика NASA APOD. Подготовлены с помощью ChatGPT."""

CSV_PATH = "data/apod_monthly_formats.csv"
X_COLUMN = "month"
Y_COLUMN = "share_pct"
FILTER_COLUMN = "media_type"

FILTER_OPTIONS = {
    "all": "Все форматы",
    "image": "Изображения",
    "video": "Видео",
    "iframe": "Встроенные материалы",
}
DEFAULT_FILTER = "all"

CHART_TYPE = "bar"
AGGREGATION = "sum"
X_IS_DATE = False

PAGE_TITLE = "NASA APOD — форматы публикаций по месяцам"
PAGE_SUBTITLE = "Январь–июнь 2025 года · 181 публикация"
FILTER_LABEL = "Формат публикации"
X_LABEL = "Месяц публикации"
Y_LABEL = "Доля публикаций, %"
SOURCE_NOTE = "Источник: NASA APOD Basic JSON · science.nasa.gov/apod"
