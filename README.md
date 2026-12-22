# LocalWhisper 5 for Windows

[Download the Windows x64 installer](https://github.com/punit732007-ai/Wisper_Flow_clone_localy_on_system/releases/download/v5.0.0/LocalWhisper_5.0.0_x64-setup.exe) · [Release notes and SHA-256](https://github.com/punit732007-ai/Wisper_Flow_clone_localy_on_system/releases/tag/v5.0.0)

Dictate in English into the field you already have open. The [Windows desktop app](desktop/) is based on [Stroiko’s Utter 0.1.3](https://github.com/Stroiko/utter/tree/e745298c99401e938983bb4d5e23a5da216e44ea) under its [MIT license](desktop/LICENSE). LocalWhisper adds a practice field, a model setup panel, clipboard protection and 35 more themes, including Liquid Glass. The application has its own database, installer and GitHub updates.

## Get started

1. Quit Utter and earlier LocalWhisper versions from the Windows tray so only one dictation app is listening. Install and open **LocalWhisper**. The installer is unsigned.
2. Leave the app online for the first launch. It downloads **Parakeet TDT 0.6B v2** for English dictation (539 MB). Switch on **Qwen3 0.6B · Utter Cleanup v2** for optional smart formatting (397 MB). Downloads are verified with SHA-256. You can also turn on formatting in Settings later.
3. Wait for **Ready**. Click **Try dictation** on Home or put your cursor in a text box in another app. Hold **Ctrl + Win**, speak a sentence, then let go of both keys. Leave the cursor in place until the words appear.

| Action | Default keys |
| --- | --- |
| Hold to talk, release to paste | Ctrl + Win |
| Start or stop hands-free dictation | Ctrl + Win + Space |
| Cancel | Esc |
| Paste the last transcript again | Alt + Shift + Z |

Change these keys in **Settings → Shortcuts**. If the paste is blocked, check the copy card or the latest entry on Home. Select a text field and use Paste last. Some elevated applications and protected fields block input from other apps. If no speech is recognized, check the microphone in Settings and the Windows microphone permission for desktop apps.

**Style** chooses capitalization and punctuation separately for personal chat, work chat, email and other apps. **Dictionary** boosts names, **Snippets** expands phrases, and **Insights** summarizes usage. **Settings → Appearance** has 39 presets and custom colors.

## Storage and compatibility

After model setup, dictation runs on the CPU without an account, Python, Ollama or an API key. Use Windows x64 with WebView2 and a CPU supporting AVX2, FMA, F16C and BMI2. Model downloads use [Utter’s releases](https://github.com/Stroiko/utter/releases). Checking for app updates contacts this repository on request.

History, settings and models live in `%LOCALAPPDATA%\LocalWhisper`. Audio saving, learning from corrections and launching at sign-in are opt-in. When learning is enabled, the app can inspect the text field for up to 30 seconds after pasting and suggest words to add to the dictionary. Style detection may use the active tab title. Closing the app hides it by default. Right-click the tray icon and choose **Quit LocalWhisper** to stop it.

This is a separate install. It leaves the previous profile in place and does not import history or settings. The [4.0 release](https://github.com/punit732007-ai/Wisper_Flow_clone_localy_on_system/releases/tag/v4.0.0) and [Python instructions](README-v4.md) are available for multilingual Whisper, Windows Speech, online providers, translation and read-aloud. Version 5 follows Utter’s English, local dictation workflow.

## Build and test

From `desktop` with Node 22+, pnpm, stable Rust for MSVC, CMake and Visual Studio C++ Build Tools installed, run in PowerShell

```powershell
pnpm install --frozen-lockfile --ignore-scripts
./scripts/fetch-llama.ps1
./scripts/fetch-vcruntime.ps1
pnpm exec tauri build --bundles nsis
pnpm test:meter
pnpm test:desktop
cargo test --locked --release --manifest-path src-tauri/Cargo.toml --lib --tests
```

The [Windows build](.github/workflows/desktop.yml) also runs the keyboard and clipboard tests on a clean Windows runner with synthetic speech. These tests need a dedicated interactive desktop. Do not type or use the clipboard during them.

## Credits

- [Utter](https://github.com/Stroiko/utter) by Stroiko, MIT. The desktop directory includes its license and attribution.
- NVIDIA [Parakeet](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v2) and [GGUF conversion](https://huggingface.co/handy-computer/parakeet-tdt-0.6b-v2-gguf), CC BY 4.0. [transcribe.cpp](https://github.com/handy-computer/transcribe.cpp), MIT.
- Utter Cleanup v2, a Qwen3-0.6B fine-tune, Apache 2.0. [llama.cpp](https://github.com/ggml-org/llama.cpp), MIT. The installer includes the CPU server, its licenses and the Microsoft Visual C++ runtime.
