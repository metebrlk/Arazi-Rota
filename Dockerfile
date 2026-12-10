FROM python:3.13-slim
WORKDIR /srv
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY frontend frontend
COPY scripts scripts
COPY regions regions
# Antakya pilot verisi imajın içinde gelir; başka bölgeler ./data klasörü bağlanarak kullanılır.
COPY data /srv/data
ENV DATA_DIR=/srv/data REGION=antakya
EXPOSE 8000
WORKDIR /srv/backend
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
