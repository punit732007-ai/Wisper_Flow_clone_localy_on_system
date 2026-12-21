"""Read or translate text from an argument, a UTF-8 file or stdin."""
import argparse
from pathlib import Path
import sys

from core.ai_refiner import ai_refiner
from core.languages import LANGUAGES
from core.speech import speaker


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("text", nargs="?")
    source.add_argument("--file", type=Path)
    parser.add_argument("-s", "--source", choices=LANGUAGES, default="en")
    parser.add_argument("-t", "--target", choices=LANGUAGES)
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--wav", type=Path, help="Save speech instead of playing it")
    output.add_argument("--text-only", action="store_true")
    args = parser.parse_args()
    try:
        text = args.file.read_text(encoding="utf-8-sig") if args.file else args.text
        if text is None:
            if sys.stdin.isatty():
                parser.error("Supply text, --file, or pipe text into stdin")
            text = sys.stdin.read()
        if not text.strip():
            parser.error("No text supplied")
        if args.wav and args.wav.exists():
            parser.error("Choose a new WAV filename")
        if args.target and args.target != args.source:
            text = ai_refiner.refine(text, args.source, mode_key="translate", target=args.target)
        print(text)
        if not args.text_only:
            speaker.speak(text, args.target or args.source, wait=True,
                          wav=str(args.wav.resolve()) if args.wav else None)
    except (OSError, RuntimeError, UnicodeError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
