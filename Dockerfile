FROM python:3.13-slim

WORKDIR /app

# Önce bağımlılıklar: requirements.txt değişmedikçe bu katman önbellekten gelir
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src

ENV PYTHONUNBUFFERED=1

# Varsayılan komut API; frontend servisi bunu compose'da ezer
CMD ["python", "src/api.py"]