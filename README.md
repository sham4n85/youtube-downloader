# YouTube Downloader

A self-hosted web app for downloading YouTube videos to your local disk. Paste a URL, pick a quality, and watch the real-time progress — all from a browser.

![Python](https://img.shields.io/badge/Python-3.11-blue) ![Docker](https://img.shields.io/badge/Docker-ready-blue) ![Port](https://img.shields.io/badge/port-5000-green)

## Features

- **Paste and download** — paste any YouTube URL and start downloading immediately
- **Quality selection** — choose from:
  - Best available (auto-selects highest quality)
  - 4K (2160p)
  - 1080p Full HD
  - 720p HD
  - 480p
  - Audio only (MP3, 192 kbps)
- **Video preview** — shows thumbnail, title, uploader, and duration before downloading
- **Real-time progress** — live progress bar showing download percentage, speed, ETA, and bytes downloaded
- **Phase tracking** — shows current phase: Downloading video → Downloading audio → Merging streams
- **Download log** — expandable log per job showing raw yt-dlp output
- **Downloaded files list** — browse all files already saved to disk with name and file size
- **Multiple concurrent downloads** — each download runs in its own background thread
- **Saves directly to disk** — files are saved to a mounted folder on the host machine (not lost when the container restarts)

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Backend | Python / Flask |
| Downloader | yt-dlp |
| Merging | ffmpeg |
| Frontend | Vanilla HTML/CSS/JS |
| Progress | Polling (`/api/status`) |
| Container | Docker |

## Quick Start

### Requirements
- Docker Desktop installed and running

### Run

```bash
git clone https://github.com/sham4n85/youtube-downloader.git
cd youtube-downloader
docker compose up -d --build
```

App is available at **http://localhost:5000**

Downloads are saved to `D:\Video` on the host machine (configured in `docker-compose.yml`). Change the volume path to suit your setup:

```yaml
volumes:
  - "/your/path/here:/downloads"
```

### Stop

```bash
docker compose down
```

## File Output

- Videos are saved as **MKV** (best quality with merged video+audio streams)
- Audio-only downloads are saved as **MP3** at 192 kbps
- Files are named after the video title
