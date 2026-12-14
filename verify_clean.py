"""Verify a Python source file in this project without machine-specific paths."""
from pathlib import Path
import argparse

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description="Check a Python file for null bytes and syntax errors")
parser.add_argument("file", nargs="?", default="booking.py", help="Python file path (default: booking.py)")
args = parser.parse_args()
path = Path(args.file)
if not path.is_absolute():
    path = ROOT / path
if not path.is_file():
    raise SystemExit(f"File not found: {path}")
content = path.read_bytes()
print(f"File: {path}")
print(f"Null bytes found: {content.count(bytes([0]))}")
print(f"File size: {len(content)} bytes")
print(f"UTF-8 BOM: {'yes' if content.startswith(bytes([239, 187, 191])) else 'no'}")
try:
    compile(content, str(path), "exec")
except SyntaxError as exc:
    raise SystemExit(f"Syntax error: {exc}")
print("File compiles successfully.")
