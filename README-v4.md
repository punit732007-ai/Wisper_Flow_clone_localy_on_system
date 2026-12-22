# LocalWhisper 4.0 for Windows

[Download the Windows x64 installer](https://github.com/punit732007-ai/Wisper_Flow_clone_localy_on_system/releases/download/v4.0.0/LocalWhisper-4.0.0-Windows-x64.exe) · [Release notes and SHA-256](https://github.com/punit732007-ai/Wisper_Flow_clone_localy_on_system/releases/tag/v4.0.0)

Run the installer and launch **LocalWhisper** from the Start menu. The installer includes the CPU runtimes and three model files. No Python installation, account, API key or Ollama is required for local dictation.

### First launch

- **Parakeet TDT 0.6B v2** is intended for English. This is the same Q5_K_M checkpoint used by [Utter for Windows 0.1.3](https://github.com/Stroiko/utter).
- **Whisper Small** supports Hindi, English and other languages. Try this first for Hinglish. Auto-detection and exact spelling can vary with the audio.
- **Windows Speech** uses an installed desktop speech language.
- **Smart formatting** optionally runs Utter Cleanup v2, a Qwen3 0.6B fine-tune, locally in Smart mode. It can change wording. Use Direct mode to skip editing.

Click the microphone or press **F8**, speak, then click again to stop. Read and correct the transcript, copy it or save a text file. Open a text or audio file to work without a microphone. For typing in another app, choose **Mini mode**, click the destination, then use the configured hotkey. Closing the main window keeps the app in mini mode by default. Quit from the tray menu. The **Models** and **Settings → Speech** controls let you change engines later.

**Dictionary** replaces phrases, **Snippets** expands shortcuts and **Style** controls capitalization and punctuation for Smart dictation. Insights uses your local history. Settings, history and custom words are saved in your Windows profile. The History window can clear saved text. The installer does not include personal data, settings or credentials.

### Engines

| Speech mode | Setup | Where audio goes |
| --- | --- | --- |
| Parakeet | Included with the installer. | This PC |
| Windows | Uses the installed Windows desktop recognizer. No separate speech model or Ollama required. | This PC |
| Whisper | Pick a model, click **Download** if needed, then **Save & Apply**. Cached models run offline. | This PC |
| Online | Choose Groq or OpenAI and supply your own speech API key. A cloud symbol appears on the HUD. | The selected provider |

Online speech sends one WAV per recording, up to 25 MB. Provider usage charges and account limits apply. Keys can also come from GROQ_API_KEY or OPENAI_API_KEY. Saved keys use Windows account protection. Keep settings private and re-enter keys if you change Windows accounts.

**AI Refiners** control text processing separately. Keep this set to **None** for fully offline Windows or Whisper dictation. Windows Smart mode adds basic punctuation and capitalization. For automatic translation or advanced writing modes, configure a text provider separately. Online transcription alone does not translate.

For source builds, Windows Speech is available with requirements-windows.txt. Downloadable model files are excluded from Git. See the Windows build instructions below.

Liquid Glass uses a translucent rounded window with highlights that follow the pointer. Glassmorphism has a grainier finish. Open **Themes & Customization** to preview the HUD finishes.

## Translation and spoken playback

[Utter](https://github.com/rsgalloway/utter) provides text playback, translation and a command-line interface. LocalWhisper already handled microphone capture, local recognition, editing and paste. This update connects those workflows through the existing Windows interface.

| Task | How to use it |
| --- | --- |
| Dictate quickly | Choose Direct for raw output. In push-to-talk mode hold Ctrl + Space and release to finish. |
| Record through pauses | In Microphone choose Toggle for manual stopping. VAD stops after speech followed by silence. |
| Translate speech | Choose a provider in **AI Refiners**. In **Mode Prompts**, choose one of 23 output languages and save. Cycle the HUD mode to Translate. The badge shows the target code. |
| Read every result | Enable **Read results aloud** under **Mode Prompts**. Playback defaults to off. Press Escape or start a new recording to stop. |
| Replay or translate a past entry | Open **History** and select a transcript. Use **Read aloud** or **Stop**. For a translated preview, select **Re-refine with Mode → translate** and copy the result to keep it. |

Translation uses your configured AI model. Choose local Ollama for offline processing with a downloaded model. Increase **Timeout (s)** in AI Refiners if the first load is slow. If translation fails, the app keeps the original in History, warns you and skips pasting. English remains the default target. The custom English translation prompt applies to English and Hindi input. Other pairs use a language-specific prompt.

Playback uses Windows PowerShell and installed System.Speech desktop voices. A matching voice is selected when available. The default voice may mispronounce other languages. Translation quality and pronunciation depend on the model and voices you install.

### Command line and Python

Run these from the project folder after installation. Text can also come from standard input. `--file` reads UTF-8.

```powershell
.\.venv\Scripts\python speak.py "Good morning"
.\.venv\Scripts\python speak.py --file notes.txt -s en -t es --text-only
.\.venv\Scripts\python speak.py "Hello" --wav greeting.wav
```

```python
from core.ai_refiner import ai_refiner
from core.speech import speaker

text = ai_refiner.refine("Good morning", "en", mode_key="translate", target="hi")
speaker.speak(text, "hi", wait=True)
```

## 🎨 35+ Handcrafted Aesthetic Themes

LocalWhisper Pro includes over 35 distinct visual themes inspired by iconic art movements, retro tech eras, lifestyle subcultures, and cutting-edge UI paradigms.

### 🏛️ Design & Art Movements
| Theme | Style Inspiration & Palette Highlights |
| :--- | :--- |
| **Minimalism** | Radical monochromatic simplicity, airy white space, subtle slate grays (`#f8f9fa`, `#343a40`). Zero visual noise. |
| **Maximalism** | "More is more!" Imperial violet, sapphire, ruby, and regal gold flourishes (`#1a0933`, `#ff007f`, `#ffd166`). |
| **Brutalism** | Raw architectural concrete, heavy black borders, unapologetic industrial yellow accents (`#e0e0e0`, `#ffdd00`, `#000000`). |
| **Bauhaus** | Form follows function: primary colors (cadmium red, cobalt blue, yellow) on crisp canvas (`#f2f0eb`, `#003049`, `#d62828`). |
| **Swiss Design** | International Typographic Style: strict mathematical grid, Helvetica spirit, striking Swiss red (`#ffffff`, `#ff0000`, `#000000`). |
| **Art Deco** | The Roaring Twenties: opulent polished brass, geometric gold lines, and midnight obsidian (`#0b1319`, `#d4af37`, `#e5c158`). |
| **Art Nouveau** | Organic botanical curves, Alphonse Mucha palette, sage vines, dusty iris, and gilded filigree (`#202a25`, `#c5a059`, `#e3d8c8`). |
| **Pop Art** | Warhol & Lichtenstein: Ben-Day halftone yellow, comic book cyan, and hot halftone red (`#ffea00`, `#00f0ff`, `#ff0055`). |
| **Psychedelic** | 1960s Summer of Love: kaleidoscopic rainbow waves, fluorescent violet, acid lime, and magenta (`#19002e`, `#4cc9f0`, `#f72585`). |
| **Mid-Century Modern**| 1950s Palm Springs: teak walnut, harvest mustard, muted burnt orange, and olive teal (`#f4ede2`, `#d95d39`, `#446b5e`). |

### 🌿 Lifestyle & Culture
| Theme | Style Inspiration & Palette Highlights |
| :--- | :--- |
| **Cottagecore** | Peaceful meadow life: soft sage green, wildflower rose, warm cream, and honeyed sunlight (`#f7f4ea`, `#738669`, `#b86b77`). |
| **Dark Academia** | Candlelit library: aged leather, Oxford mahogany, antique parchment, and deep Oxford burgundy (`#1f1917`, `#c49a45`, `#dfd5c6`). |
| **Industrial** | Loft warehouse: distressed iron, weathered concrete, raw red brick, and hazard stripes (`#242526`, `#f39c12`, `#e1e2e3`). |
| **Victorian** | Gaslamp era elegance: rich damask crimson, polished brass, dark walnut, and deep forest ivy (`#1a1215`, `#9b2226`, `#d4af37`). |

### 🚀 Tech & Futurism
| Theme | Style Inspiration & Palette Highlights |
| :--- | :--- |
| **Corporate Memphis** | Tech startup joy: vibrant flat pastels, playful human blues, peach, and cheerful mint (`#f3f0ff`, `#38d9a9`, `#6741d9`). |
| **Solarpunk** | Harmonious eco-future: solar panel blue, golden sunbeams, lush chlorophyll green, and stained glass (`#1b2d2a`, `#fbc02d`, `#4caf50`). |
| **Cyberpunk** | High tech, low life: neon hot pink, electric cyan, laser yellow, and dystopian noir (`#05050d`, `#ff007f`, `#00f0ff`). |
| **Steampunk** | Clockwork brass: Victorian copper pipes, rivets, burnished bronze, and amber pressure gauges (`#1f1712`, `#b8860b`, `#cd7f32`). |
| **Retro-Futurism** | 1960s Space Age: chrome silver, radar mint, atomic teal, and Apollo rocket orange (`#13222a`, `#f26419`, `#d1f0ea`). |
| **Y2K Aesthetic** | Turn of the Millennium: translucent bubblegum, brushed aluminum, cyber silver, and electric lime (`#0f1626`, `#00e5ff`, `#ff4081`). |

### 🕹️ Retro & Nostalgia
| Theme | Style Inspiration & Palette Highlights |
| :--- | :--- |
| **Vaporwave** | A E S T H E T I C : Arizona green tea teal, pastel magenta, Windows 95 icons, and Roman statues (`#2b1055`, `#01cdfe`, `#ff71ce`). |
| **Synthwave / Outrun**| Cruising at midnight: wireframe sun, laser neon pink, electric violet, and deep grid horizon (`#130924`, `#f706cf`, `#2de2e6`). |
| **Pixel Art / 8-Bit** | Classic Game Boy & NES nostalgia: Game Boy pea-soup green, crisp 8-bit borders, and arcade hues (`#0f380f`, `#9bbc0f`, `#306230`). |
| **Acid Graphics** | 90s rave culture: high-contrast distorted acid yellow, radioactive green on deep black (`#000000`, `#d4ff00`, `#00ff66`). |
| **Glitch Core** | Chromatic aberration: offset red/cyan RGB channels, CRT scanline vibrations, and raw telemetry (`#0a0a0f`, `#ff0055`, `#00ffff`). |

### 📱 Modern UI Paradigms
| Theme | Style Inspiration & Palette Highlights |
| :--- | :--- |
| **Flat Design** | Pure 2D clarity: zero skeuomorphic gradients, high clarity turquoise and crisp white (`#2c3e50`, `#1abc9c`, `#ecf0f1`). |
| **Material Design** | Google's digital paper: authentic elevation sheets, deep indigo foundation, and vibrant pink accent (`#121212`, `#bb86fc`, `#03dac6`). |
| **Neo-Brutalism** | Modern web trend: thick 2px black outlines, quirky drop shadows, creamy background, and neon lime (`#fbfbf7`, `#a9ff1c`, `#000000`). |
| **Skeuomorphism** | Classic tactile realism: embossed beveled edges, stitched leather feel, and deep brushed slate (`#2b2e33`, `#409eff`, `#dcdfe6`). |
| **Dark Mode / Night** | True OLED deep pure black: maximum battery efficiency, midnight tones, and cool ice blue accents (`#000000`, `#38bdf8`, `#22c55e`). |
| **Minimalist UI** | Ultra refined interface design: airy off-white canvas, graphite borders, and calm steel accents (`#fcfcfc`, `#27272a`, `#18181b`). |
| **Complexion Reduction** | Apple Music / Instagram style: ultra bold headlines, massive white space, and stark black-only elements (`#ffffff`, `#000000`, `#ff3b30`). |

### ✨ Glass & Special Effects
| Theme | Style Inspiration & Palette Highlights |
| :--- | :--- |
| **Glassmorphism** | Frosted glass aesthetic: semi-translucent panes, blurred light borders, and deep crystal tones (`#0d131f`, `#4fc3f7`, `#f0f4f8`). |
| **Liquid Glass** | High-clarity refractive water droplets: oceanic aquamarine, bright prism refractions, and deep teal (`#041b24`, `#00e5ff`, `#e0f7fa`). |
| **Default Dark (Mocha)** | Original sleek Catppuccin-inspired dark theme with soft lavender blue accents (`#1e1e2e`, `#89b4fa`, `#cdd6f4`). |
| **🛠️ Custom Theme** | Complete freedom: pick your own custom colors for windows, text, accents, status indicators, and HUD states! |

---

## 🛠️ App Customization Options

### 1. Floating HUD Layout Presets
Choose the HUD shape and size that best fits your screen workflow:
- **Compact Pill (Default, 270×48)**: Balanced curved capsule with visualizer bars, mode badge, and quick settings icons.
- **Classic Dock Bar (320×42)**: Sleek horizontal dock with refined corners and wide mode display.
- **Expanded Island (310×64)**: Larger capsule with expanded audio waveform bars and prominent badge typography.
- **Minimal Dot (200×38)**: Distraction-free compact indicator for focused writing.

### 2. Custom Wallpaper Integration
- Select your own background image (`.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`).
- Wallpapers are automatically scaled and tiled cleanly into application windows and dialogs.
- Clear or change wallpaper anytime with one click in the Themes Studio.

### 3. Typography & Sizing
- Switch application font family seamlessly across **Segoe UI**, **Cascadia Code**, **Consolas**, **Roboto**, **Helvetica**, **Arial**, **Georgia**, **Courier New**, and **Impact**.

---

## 🚀 Quick Start & Installation

### Option A: Run from Source

#### Prerequisites
- **Python 3.11 or 3.12** installed on Windows.
- Optional: NVIDIA GPU with CUDA drivers (for instant GPU inference).

#### 1. Clone the Repository
```bash
git clone https://github.com/punit732007-ai/Wisper_Flow_clone_localy_on_system.git
cd Wisper_Flow_clone_localy_on_system
```

#### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

#### 3. Run LocalWhisper Pro
```bash
python main.py
```
*(Or simply double-click `run.bat`)*

---

### Option B: Using Ollama for 100% Offline AI Post-Processing

1. Download Ollama for Windows from [ollama.com/download](https://ollama.com/download).
2. Open PowerShell or Command Prompt and download a fast model:
   ```bash
   ollama run llama3.1:8b
   # or ultra-fast compact models:
   ollama run qwen2.5:3b
   ```
3. Open LocalWhisper Pro Settings (⚙️) -> **"🧠 AI Refiners"** -> Select **Ollama** -> Choose your model -> Click **Save & Apply**.

---

## 💡 How to Access Themes & Customization

You can open the Themes Studio in 3 different convenient ways:
1. **Right-Click the Floating HUD**: Select **`🎨 Themes & Customization...`** from the context menu. You can also change the Layout Style directly from this menu!
2. **System Tray Icon**: Right-click the LocalWhisper Pro tray icon near your Windows clock and select **`🎨 Themes & Customization...`**.
3. **Settings Dialog**: Open Settings (⚙️) -> Go to the **`🎨 Appearance`** tab -> Select any theme directly from the dropdown or click **`✨ Open Themes & Customization Studio`**.

---

## 🧪 Automated Test Suite

Use an isolated profile for tests to protect your app settings. In a fresh PowerShell session run these commands, then close that session.

```powershell
uv pip install pytest
$env:USERPROFILE = (New-Item -ItemType Directory -Force "$env:TEMP\localwhisper-tests").FullName
.\.venv\Scripts\python -m pytest tests --ignore=tests/test_suite.py -q
```

The excluded file is a legacy runner that imports tests already collected directly.

## Architecture and privacy

- `main.py` queues recording controls on the HUD thread. `core/pipeline.py` runs transcription and refinement independently of Windows UI and paste actions. History stores the original, result and language codes before paste.
- `core/speech.py` sends text to the Windows synthesizer over standard input. No remote speech service is required.
- Windows and Whisper process audio locally. Online speech providers receive audio. Remote AI refiners receive transcript text. Local history stores up to 500 entries in the .localwhisper folder under your Windows profile. Use **Clear All** in History to remove them.
- Clipboard mode temporarily copies results and attempts to restore previous text. Windows clipboard history may retain them. Non-text clipboard formats are not restored.

---

## 📄 License & Credits

Distributed under the MIT License. Built with love for privacy-conscious developers and power users.


## Build the Windows installer

Use Windows x64, Python 3.12, a clean virtual environment and Inno Setup 6. Run from the repository root.

~~~powershell
python -m pip install -r packaging/requirements-build.txt
python -m PyInstaller --noconfirm LocalWhisper.spec
python packaging/stage.py
ISCC.exe packaging/LocalWhisper.iss
~~~

The staging step verifies the public weight files and llama.cpp archive by SHA-256. The manual Windows workflow checks the frozen app with --self-test before creating a draft release. For model and runtime attribution see [third-party notices](packaging/NOTICE.txt).
