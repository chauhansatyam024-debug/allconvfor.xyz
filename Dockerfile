FROM python:3.12-slim

# System dependencies
RUN apt-get update && apt-get install -y \
    libreoffice pandoc ffmpeg imagemagick wkhtmltopdf \
    poppler-utils curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

COPY . .
RUN mkdir -p /tmp/uc_uploads /tmp/uc_outputs

EXPOSE 8000
CMD ["gunicorn", "app:app", "--bind", "0.0.0.0:8000", "--workers", "2", "--timeout", "300"]
