import asyncio
import sys

try:
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as SessionManager,
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
    )
except ImportError:
    print("Package 'winrt-Windows.Media.Control' belum terinstall.")
    print("Jalankan: pip install winrt-Windows.Media.Control")
    sys.exit(1)


STATUS_MAP = {
    PlaybackStatus.CLOSED: "CLOSED",
    PlaybackStatus.OPENED: "OPENED",
    PlaybackStatus.CHANGING: "CHANGING",
    PlaybackStatus.STOPPED: "STOPPED",
    PlaybackStatus.PLAYING: "PLAYING",
    PlaybackStatus.PAUSED: "PAUSED",
}


async def dump_sessions():
    manager = await SessionManager.request_async()
    sessions = manager.get_sessions()

    if not sessions:
        print("Tidak ada media session yang aktif saat ini.")
        return

    print(f"Ditemukan {len(sessions)} media session:\n" + "-" * 50)
    for idx, session in enumerate(sessions, start=1):
        app_id = session.source_app_user_model_id
        playback_info = session.get_playback_info()
        status = STATUS_MAP.get(playback_info.playback_status, str(playback_info.playback_status))

        print(f"[{idx}] Source App ID : {app_id}")
        print(f"    Status        : {status}")

        try:
            props = await session.try_get_media_properties_async()
            print(f"    Title         : {props.title}")
            print(f"    Artist        : {props.artist}")
            print(f"    Album Title   : {props.album_title}")
            print(f"    Album Artist  : {props.album_artist}")
        except Exception as e:
            print(f"    Media Props   : <gagal baca: {e}>")

        try:
            timeline = session.get_timeline_properties()
            pos = timeline.position.total_seconds()
            end = timeline.end_time.total_seconds()
            print(f"    Position      : {pos:.1f}s / {end:.1f}s")
        except Exception as e:
            print(f"    Timeline      : <gagal baca: {e}>")

        print("-" * 50)


if __name__ == "__main__":
    asyncio.run(dump_sessions())
