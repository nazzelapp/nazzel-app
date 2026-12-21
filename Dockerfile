FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/home/user

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && pip install -U yt-dlp

RUN useradd -m -u 1000 user
WORKDIR /app
COPY --chown=user:user . /app
RUN mkdir -p /app/app/downloads /app/app/cache && chown -R user:user /app
USER user

ENV PORT=7860
EXPOSE 7860
CMD ["python3", "app/server.py", "--port", "7860", "--lan"]
