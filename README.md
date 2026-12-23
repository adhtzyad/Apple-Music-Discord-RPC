# Apple Music Discord RPC (Windows)

Lightweight Python bridge that shows what you're playing on the **Apple Music (Microsoft Store)** app as your **Discord Listening** status.

No sketchy third-party clients, no user tokens, no `.exe` bloat — just a single `.pyw` script running quietly in the background.

## What it does
- Reads track info directly from Windows Media Controls (`GlobalSystemMediaTransportControls`)
- Splits Apple Music's `"Artist — Album"` format cleanly
- Fetches album artwork from the iTunes Search API and caches it locally
- Shows song title, artist, album, and a live progress bar (`ActivityType.LISTENING`)
- Clears your status automatically when paused or when Apple Music is closed
- Auto-reconnects if Discord restarts
- Only sends updates when the track changes or you seek (low CPU/memory usage)

## Setup

### 1. Create a Discord Application
1. Go to the [Discord Developer Portal](https://discord.com/developers/applications) and click **New Application**.
2. Name it whatever you want shown on your profile (e.g. `Apple Music`).
3. Copy the **Application ID** (Client ID) from **General Information**.

### 2. Install & Auto-start
1. Download or clone this repository.
2. Run `install.bat` — this installs the Python dependencies, creates `.env`, and adds a startup entry in `shell:startup`.
3. Open `.env` and paste your Client ID:
   ```env
   CLIENT_ID=your_application_id_here
   ```
4. Double-click `apple_music_rpc.pyw` to start it right away (or reboot to let it auto-start).

## Troubleshooting
- **Status not showing?** Check `apple_music_rpc.log` for errors, and make sure **Activity Privacy** (*Share your detected activities with others*) is enabled in Discord settings.
- **Wrong or missing cover art?** Delete `cover_cache.json` and restart the script to re-fetch.
- **Restarting the script:** End `pythonw.exe` in Task Manager (or run `taskkill /IM pythonw.exe /F`) and launch `apple_music_rpc.pyw` again.
