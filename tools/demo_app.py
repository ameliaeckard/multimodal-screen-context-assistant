# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Opens the local synthetic form in the default browser. It provides a repeatable fixture without a network service.
# -------------------------
import argparse
from pathlib import Path
import webbrowser

def main(argv=None):
    parser = argparse.ArgumentParser(description="Launch a local synthetic form.")
    parser.add_argument("--print-path", action="store_true")
    args = parser.parse_args(argv)
    path = Path(__file__).resolve().parent / "demo_form.html"
    if args.print_path:
        print(path)
    elif not webbrowser.open(path.as_uri()):
        print("Open this local file in your browser:", path)

if __name__ == "__main__":
    main()
