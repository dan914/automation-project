FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1     PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends     build-essential curl git locales     && rm -rf /var/lib/apt/lists/*

# Optional: install yt-dlp as a global CLI
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir yt-dlp

# TwitchDownloaderCLI is .NET-based; document manual install in README.
# (Optional layer could add dotnet-runtime & download release binary.)

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "-m", "aivtuber.cli", "--help"]