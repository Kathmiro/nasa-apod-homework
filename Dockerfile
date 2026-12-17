FROM python:3.12-slim

WORKDIR /app
COPY requirements-clean.txt .
RUN python -m pip install --no-cache-dir -r requirements-clean.txt
COPY src/clean.py ./src/clean.py

CMD ["python", "src/clean.py"]
