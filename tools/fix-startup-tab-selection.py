#!/usr/bin/env python3
from pathlib import Path
import re
import sys


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: set-original-rubika-version.py <decoded-apk-directory>")

    root = Path(sys.argv[1])
    yml = root / "apktool.yml"
    if not yml.is_file():
        raise RuntimeError(f"Required file missing: {yml}")

    metadata = yml.read_text(encoding="utf-8")
    metadata, code_count = re.subn(r"(?m)^(\\s+versionCode:)\\s*\\d+\\s*$", r"\\g<1> 425", metadata)
    metadata, name_count = re.subn(r"(?m)^(\\s+versionName:)\\s*.*$", r"\\g<1> 4.2.5", metadata)

    if code_count != 1 or name_count != 1:
        raise RuntimeError(f"Unexpected version metadata entries: versionCode={code_count}, versionName={name_count}")

    yml.write_text(metadata, encoding="utf-8")
    print("Original Rubika UI and navigation are preserved.")
    print("Application version metadata set to 4.2.5 / 425.")


if __name__ == "__main__":
    main()
