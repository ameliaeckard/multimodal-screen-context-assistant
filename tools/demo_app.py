"""Launch a local-only controlled configuration form; no network service."""
import argparse
from pathlib import Path
import subprocess
import sys
import webbrowser


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--native", action="store_true", help="Use standard Windows WinForms controls")
    p.add_argument("--print-path", action="store_true", help="Print the local demo path without launching")
    args = p.parse_args(argv)
    root = Path(__file__).resolve().parent
    if args.native:
        if sys.platform != "win32":
            p.error("Native WinForms demo is Windows-only; omit --native for browser fallback.")
        path = root / "demo_native.ps1"
        if args.print_path:
            print(path)
            return
        try:
            result = subprocess.run(["powershell.exe", "-NoProfile", "-STA", "-File", str(path)])
            if result.returncode:
                p.error("Native demo could not start; use browser fallback. Do not change execution policy.")
        except OSError:
            p.error("Windows PowerShell unavailable; use browser fallback.")
    else:
        path = root / "demo_form.html"
        if args.print_path:
            print(path)
            return
        if not webbrowser.open(path.as_uri()):
            print("Open this local file in your browser:", path)


if __name__ == "__main__":
    main()
