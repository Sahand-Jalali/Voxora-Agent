# Voxora

Voxora is a desktop text-to-speech studio. It turns written text into an MP3 using an OpenAI-compatible AI service, with controls for language, speaking style, and voice. An optional text-adaptation step can rewrite or translate the input before speech is generated.

## Features

- Enter or paste text in a single-page desktop interface.
- Choose a spoken language, vocal tone, and synthetic voice.
- Optionally rewrite or translate the text for the selected language and tone before synthesis.
- Generate an MP3, play or pause it, view playback progress, and save a copy.
- Use a responsive dark interface with basic input validation and status notifications.

## How it works

1. The user enters text and selects a language, tone, and voice.
2. If Smart AI Adapt is enabled, the text is sent to the configured chat model. The model returns a spoken script intended to preserve the original meaning while matching the selected language and tone.
3. The script (or the original text when adaptation is off) is sent to the configured text-to-speech model with language, tone, pacing, and clarity instructions.
4. The returned audio is streamed to an MP3 file in a temporary `voxora_audio` directory on the computer.
5. The app loads that file into its local playback controls. The user can play or pause it and save a copy through the file picker.

The adaptation step is optional. With it disabled, Voxora sends the original text directly to speech synthesis. With it enabled, the adapted script may replace the text shown in the editor.

## Languages, tones, and voices

The current language choices are Persian (Farsi), English (US), Arabic, French, German, Spanish, Turkish, Japanese, and Russian. Available tones are Friendly, Professional, Calm, Energetic, Storyteller, and Serious. The selectable voices are Alloy, Nova, Coral, Ash, Echo, Onyx, Sage, and Shimmer.

These are the options configured in the current application; availability and output quality also depend on the configured AI service and its models.

## Requirements

- Python 3.10 or newer.
- An internet connection and valid credentials for the configured OpenAI-compatible API service.
- `ffplay` (from FFmpeg) or `gst-play-1.0` for audio playback. `ffprobe` (from FFmpeg) is used to determine the audio duration; playback progress still works without it, but the duration may be unavailable.

The desktop interface is built with Flet. Network requests use the OpenAI Python SDK and an HTTP client. `socksio` is included for SOCKS proxy support.

## Installation and launch

From the repository root, create and activate a virtual environment, then install the dependencies:

```bash
python -m venv .venv
```

On macOS or Linux:

```bash
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install the packages and start the desktop app:

```bash
python -m pip install -r requirements.txt
python main.py
```

## Configuration

The API endpoint, API credential, model identifiers, supported languages, tones, and voices are currently defined in [`voxora/config.py`](voxora/config.py). The service uses an OpenAI-compatible API endpoint. The chat model is used only when Smart AI Adapt is enabled; the text-to-speech model is used for every generation.

Keep API credentials private. Do not publish real credentials in source control, screenshots, or documentation. For a shared or deployed version, load credentials from a secure environment or secrets manager instead of committing them in application source.

Proxy environment variables are respected by the HTTP client. The entry point also normalizes the `socks://` scheme to `socks5://` for compatibility.

## Project structure

```text
.
├── assets/
│   └── voxora_logo.jpg       # Application logo
├── docs/
│   ├── Voxora_Project_Overview_EN.pdf
│   └── Voxora_Project_Overview_FA.pdf
├── voxora/
│   ├── app.py                # Flet interface and application flow
│   ├── config.py             # API, model, language, tone, and voice settings
│   ├── components/           # Reusable interface components
│   ├── services/
│   │   ├── tts_service.py    # Optional text adaptation and speech generation
│   │   └── audio_player.py   # Local playback and duration tracking
│   └── theme/                # Colors, typography, spacing, and theme setup
├── main.py                   # Desktop application entry point
├── requirements.txt
└── README.md
```

## Notes and limitations

- Text adaptation and speech generation require network access. The app displays a notification if a request fails.
- Generated audio is first stored in the operating system's temporary directory. The app does not maintain a project library or history.
- The editor displays a 5,000-character counter, but the current interface does not enforce that value as a hard input limit.
- The download action offers a save dialog. If the dialog is unavailable or cancelled, the app attempts to copy the MP3 to the user's `Downloads` directory.
- Playback requires a supported local audio player (`ffplay` or `gst-play-1.0`).
- This repository does not currently include an automated test suite.

## Documentation

The [`docs/`](docs/) directory contains short project-overview PDFs in English and Persian. The Persian version is also available at the repository root as `Voxora_Project_Overview_FA.pdf`.
