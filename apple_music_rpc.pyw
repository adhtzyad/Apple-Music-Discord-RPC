import asyncio
import json
import logging
import os
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional, Tuple

import aiohttp
from dotenv import load_dotenv
from pypresence import AioPresence, ActivityType
from pypresence.exceptions import DiscordNotFound, InvalidID, PipeClosed
from winrt.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as SessionManager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
)

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "apple_music_rpc.log"
CACHE_FILE = BASE_DIR / "cover_cache.json"
ENV_FILE = BASE_DIR / ".env"

POLL_INTERVAL = 2.0
RECONNECT_DELAY = 5.0
SEEK_THRESHOLD = 3.0


def setup_logging() -> logging.Logger:
    logger = logging.getLogger("apple_music_rpc")
    logger.setLevel(logging.INFO)
    handler = RotatingFileHandler(
        LOG_FILE, maxBytes=512 * 1024, backupCount=2, encoding="utf-8"
    )
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    return logger


logger = setup_logging()


def parse_artist_album(raw_artist: str, raw_album: str) -> Tuple[str, str]:
    """Pisahkan format 'Artis — Album' dari Apple Music jika album_title kosong."""
    artist = (raw_artist or "").strip()
    album = (raw_album or "").strip()

    if not album and " \u2014 " in artist:
        parts = artist.split(" \u2014 ", 1)
        artist = parts[0].strip()
        album = parts[1].strip()

    return artist or "Unknown Artist", album


class CoverArtCache:
    def __init__(self, cache_path: Path):
        self.cache_path = cache_path
        self._cache: dict[str, Optional[str]] = {}
        self._load()

    def _load(self) -> None:
        if self.cache_path.exists():
            try:
                self._cache = json.loads(self.cache_path.read_text(encoding="utf-8"))
            except Exception as e:
                logger.warning(f"Gagal membaca cache cover art: {e}")
                self._cache = {}

    def _save(self) -> None:
        try:
            self.cache_path.write_text(
                json.dumps(self._cache, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception as e:
            logger.warning(f"Gagal menyimpan cache cover art: {e}")

    async def get_cover_url(
        self, http: aiohttp.ClientSession, title: str, artist: str, album: str
    ) -> Optional[str]:
        key = f"{artist}||{album}||{title}".lower()
        if key in self._cache:
            return self._cache[key]

        query = f"{artist} {title}".strip()
        url = "https://itunes.apple.com/search"
        params = {"term": query, "entity": "song", "limit": "5"}

        cover_url: Optional[str] = None
        try:
            async with http.get(
                url, params=params, timeout=aiohttp.ClientTimeout(total=5)
            ) as resp:
                if resp.status == 200:
                    data = await resp.json(content_type=None)
                    results = data.get("results", [])
                    if results:
                        # Prioritaskan hasil yang albumnya cocok jika ada
                        chosen = results[0]
                        if album:
                            album_lower = album.lower()
                            for item in results:
                                if album_lower in item.get("collectionName", "").lower():
                                    chosen = item
                                    break
                        art = chosen.get("artworkUrl100")
                        if art:
                            cover_url = art.replace("100x100bb", "512x512bb")
        except Exception as e:
            logger.warning(f"Gagal fetch cover art iTunes untuk '{query}': {e}")

        self._cache[key] = cover_url
        self._save()
        return cover_url


async def get_apple_music_state(manager: SessionManager) -> Optional[dict]:
    sessions = manager.get_sessions()
    target_session = None
    for session in sessions:
        app_id = session.source_app_user_model_id or ""
        if "AppleMusic" in app_id:
            target_session = session
            break

    if target_session is None:
        return None

    playback = target_session.get_playback_info()
    if playback.playback_status != PlaybackStatus.PLAYING:
        return None

    props = await target_session.try_get_media_properties_async()
    title = (props.title or "").strip()
    if not title:
        return None

    artist, album = parse_artist_album(props.artist, props.album_title)

    timeline = target_session.get_timeline_properties()
    position = max(0.0, timeline.position.total_seconds())
    duration = max(0.0, timeline.end_time.total_seconds())

    return {
        "title": title,
        "artist": artist,
        "album": album,
        "position": position,
        "duration": duration,
    }


async def run_bridge(client_id: str) -> None:
    cache = CoverArtCache(CACHE_FILE)
    manager = await SessionManager.request_async()

    rpc: Optional[AioPresence] = None
    is_connected = False
    has_presence = False

    last_track_key: Optional[Tuple[str, str, str]] = None
    last_start_ts: Optional[float] = None

    async with aiohttp.ClientSession() as http:
        while True:
            try:
                if not is_connected:
                    rpc = AioPresence(client_id)
                    await rpc.connect()
                    is_connected = True
                    has_presence = False
                    last_track_key = None
                    last_start_ts = None
                    logger.info("Terhubung ke Discord RPC.")

                state = await get_apple_music_state(manager)

                if state is None:
                    if has_presence and rpc is not None:
                        await rpc.clear()
                        has_presence = False
                        last_track_key = None
                        last_start_ts = None
                        logger.info("Presence dihapus (pause / Apple Music ditutup).")
                else:
                    track_key = (state["title"], state["artist"], state["album"])
                    now = time.time()
                    calc_start = now - state["position"]

                    track_changed = track_key != last_track_key
                    seeked = (
                        last_start_ts is not None
                        and abs(calc_start - last_start_ts) > SEEK_THRESHOLD
                    )

                    if track_changed or seeked or not has_presence:
                        cover_url = await cache.get_cover_url(
                            http, state["title"], state["artist"], state["album"]
                        )

                        payload = {
                            "activity_type": ActivityType.LISTENING,
                            "details": state["title"][:128],
                            "state": state["artist"][:128],
                            "start": int(calc_start),
                        }
                        if state["duration"] > 0:
                            payload["end"] = int(calc_start + state["duration"])
                        if cover_url:
                            payload["large_image"] = cover_url
                        if state["album"]:
                            payload["large_text"] = state["album"][:128]

                        await rpc.update(**payload)
                        has_presence = True
                        last_track_key = track_key
                        last_start_ts = calc_start

            except (DiscordNotFound, PipeClosed, ConnectionRefusedError, BrokenPipeError, OSError) as e:
                if is_connected:
                    logger.warning(f"Koneksi Discord terputus ({e}). Mencoba reconnect...")
                is_connected = False
                has_presence = False
                last_track_key = None
                last_start_ts = None
                if rpc is not None:
                    try:
                        rpc.close()
                    except Exception:
                        pass
                    rpc = None
                await asyncio.sleep(RECONNECT_DELAY)
                continue
            except InvalidID:
                logger.error("CLIENT_ID tidak valid. Periksa file .env.")
                return
            except Exception as e:
                logger.error(f"Error tidak terduga: {e}", exc_info=True)

            await asyncio.sleep(POLL_INTERVAL)


def main() -> None:
    load_dotenv(ENV_FILE)
    client_id = os.getenv("CLIENT_ID", "").strip()
    if not client_id or client_id == "your_discord_client_id_here":
        logger.error("CLIENT_ID belum diisi di file .env.")
        return

    try:
        asyncio.run(run_bridge(client_id))
    except KeyboardInterrupt:
        logger.info("Bridge dihentikan oleh user.")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)


if __name__ == "__main__":
    main()
