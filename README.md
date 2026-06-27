# Shotr

A lightweight Windows screen-capture tool: snip a region, mark it up, edit it with AI, copy or upload it — plus screen recording and video downloading. Lives in your system tray.

## Download

Grab the latest **`Shotr-vX.Y.Z-win64.zip`** from the [Releases page](../../releases), extract it anywhere, and run `Shotr.exe`. No Python or installer required.

> Windows may show a SmartScreen warning ("Windows protected your PC") because the app isn't code-signed. Click **More info → Run anyway**.

## Usage

- Press **Ctrl+Shift+S** to capture a region of the screen.
- Mark it up, copy to clipboard, save, or upload.
- **AI editing** uses Google Gemini. Bring your own free API key: open **Settings** from the tray icon and paste your [Gemini API key](https://aistudio.google.com/apikey).

## Features

- Region screenshot with annotation
- AI image editing (Gemini)
- Screen recording (ffmpeg bundled)
- Video downloading (yt-dlp)
- Anonymous image upload (Imgur)

## Building from source

```sh
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python src/main.py          # run from source
pyinstaller shotr.spec --noconfirm   # build dist/Shotr/Shotr.exe
```
