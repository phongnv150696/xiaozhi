from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse


ROOT = (Path(__file__).resolve().parent / "xiaozhi-nextjs" / "out").resolve()
BLOCKED_EXTENSIONS = {".env", ".py", ".sqlite3", ".db", ".log", ".bak", ".sh", ".bat", ".ps1", ".pem", ".key"}


class NextExportHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        super().end_headers()

    def do_GET(self):
        raw_path = unquote(urlparse(self.path).path)
        parts = [p for p in raw_path.split("/") if p]
        if (
            ".." in parts
            or any(p.startswith(".") for p in parts)
            or Path(raw_path).suffix.lower() in BLOCKED_EXTENSIONS
        ):
            self.send_error(403, "Forbidden")
            return
        super().do_GET()

    def translate_path(self, path):
        parsed_path = unquote(urlparse(path).path).lstrip("/")

        if not parsed_path:
            return str(ROOT / "index.html")

        candidate = (ROOT / parsed_path).resolve()
        if str(candidate).startswith(str(ROOT)) and candidate.is_file():
            return str(candidate)

        html_candidate = (ROOT / f"{parsed_path}.html").resolve()
        if str(html_candidate).startswith(str(ROOT)) and html_candidate.is_file():
            return str(html_candidate)

        return str(ROOT / "__not_found__")


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 3000), NextExportHandler)
    print("Serving Xiaozhi frontend at http://127.0.0.1:3000")
    server.serve_forever()
