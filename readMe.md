# PDF AudioBook Generator

A desktop application written in Python that converts PDF documents into audiobook-style MP3 files using either local Windows text-to-speech engines or Microsoft Edge Neural Voices.

The application was originally developed to make academic literature and course books easier to consume while exercising, commuting, or recovering from injury.

## Features

* Convert PDF documents into audio files
* Generate one MP3 file per page
* Support for Swedish and English voices
* Microsoft Edge Neural Voices
* Local Windows TTS support
* Multithreaded processing for faster generation
* Select custom page ranges
* Automatic output folder creation
* Resume generation by skipping already existing files
* Simple desktop GUI built with Tkinter

## Supported Voices

### Swedish

* Sofie Neural (`sv-SE-SofieNeural`)

### English

* Aria Neural (`en-US-AriaNeural`)

## How It Works

1. Select a PDF file.
2. Choose language.
3. Choose voice engine.
4. Select page range.
5. Select thread count.
6. Generate MP3 files.

Output files are stored in:

```text
audio/
└── PDF_NAME/
    ├── page_0001.mp3
    ├── page_0002.mp3
    ├── page_0003.mp3
```

## Installation

Install dependencies:

```bash
pip install pymupdf edge-tts pyttsx3
```

## Run

```bash
python pdf_audio_desktop.py
```

## Threading

When using Microsoft Edge Neural Voices, the application can process multiple pages simultaneously.

Available options:

* 5 Thread
* 10 Threads
* 25 Threads
* 50 Threads
* 100 Threads

Additional thread counts can easily be added depending on system performance and network limitations.

## Retry Logic

The application includes automatic retry functionality.

If a page generation fails:

* Retry 1
* Retry 2
* Retry 3

Failed pages are reported in the application output window.

## Future Improvements

* M4B audiobook generation
* Chapter detection
* Drag and drop PDF support
* Audio player integration
* Progress bar
* Export complete audiobook with chapter markers
* Docker packaging
* Automatic language detection

## Motivation

This project started as a personal utility tool to convert university course literature into audio format for easier studying while away from the computer.

The project evolved into an experiment involving:

* PDF processing
* Speech synthesis
* Parallel processing
* Desktop application development
* User experience design

## Technologies

* Python
* Tkinter
* PyMuPDF
* Edge TTS
* pyttsx3
* ThreadPoolExecutor

## License

MIT License
