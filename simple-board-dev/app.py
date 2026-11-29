from __future__ import annotations

import json
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4


PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
POSTS_FILE = DATA_DIR / "posts.json"
PAGE_FILE = PROJECT_DIR / "static" / "index.html"
HOST = "127.0.0.1"
PORT = 8001


def read_posts() -> list[dict]:
    DATA_DIR.mkdir(exist_ok=True)
    if not POSTS_FILE.exists():
        POSTS_FILE.write_text("[]\n", encoding="utf-8")
    try:
        posts = json.loads(POSTS_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError("게시글 파일의 JSON 형식이 올바르지 않습니다.") from exc
    if not isinstance(posts, list):
        raise ValueError("게시글 파일은 목록 형식이어야 합니다.")
    return posts


def write_posts(posts: list[dict]) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    temporary_file = POSTS_FILE.with_suffix(".tmp")
    temporary_file.write_text(
        json.dumps(posts, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_file.replace(POSTS_FILE)


class BoardHandler(BaseHTTPRequestHandler):
    def send_json(self, status_code: int, value: object) -> None:
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            value = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("작성 내용을 읽을 수 없습니다.") from exc
        if not isinstance(value, dict):
            raise ValueError("작성 내용 형식이 올바르지 않습니다.")
        return value

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            try:
                page = PAGE_FILE.read_bytes()
            except OSError:
                self.send_error(500, "게시판 화면 파일을 찾을 수 없습니다.")
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)
            return

        if path == "/api/posts":
            try:
                posts = read_posts()
            except ValueError as exc:
                self.send_json(500, {"error": str(exc)})
                return
            posts.sort(key=lambda post: post.get("created_at", ""), reverse=True)
            self.send_json(200, posts)
            return

        if path == "/health":
            self.send_json(200, {
                "status": "ok",
                "posts_file": str(POSTS_FILE),
                "posts_file_exists": POSTS_FILE.exists(),
            })
            return

        self.send_json(404, {"error": "요청한 주소를 찾을 수 없습니다."})

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/posts":
            self.send_json(404, {"error": "요청한 주소를 찾을 수 없습니다."})
            return
        try:
            payload = self.read_json_body()
            title = str(payload.get("title", "")).strip()
            author = str(payload.get("author", "")).strip()
            content = str(payload.get("content", "")).strip()
            if not title:
                raise ValueError("글 제목을 입력해 주세요.")
            if len(title) > 120:
                raise ValueError("글 제목은 120자 이내로 입력해 주세요.")
            if not author:
                raise ValueError("작성자를 입력해 주세요.")
            if len(author) > 40:
                raise ValueError("작성자는 40자 이내로 입력해 주세요.")
            if not content:
                raise ValueError("내용을 입력해 주세요.")
            if len(content) > 5000:
                raise ValueError("내용은 5,000자 이내로 입력해 주세요.")

            posts = read_posts()
            post = {
                "id": str(uuid4()),
                "title": title,
                "author": author,
                "content": content,
                "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            }
            posts.append(post)
            write_posts(posts)
        except ValueError as exc:
            self.send_json(400, {"error": str(exc)})
            return
        except OSError as exc:
            self.send_json(500, {"error": f"게시글 파일을 저장하지 못했습니다: {exc}"})
            return
        self.send_json(201, post)

    def log_message(self, message_format: str, *args: object) -> None:
        print(f"[{self.log_date_time_string()}] {self.client_address[0]} {message_format % args}", flush=True)


def main() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    if not POSTS_FILE.exists():
        write_posts([])
    try:
        server = ThreadingHTTPServer((HOST, PORT), BoardHandler)
    except OSError as exc:
        print(f"서버를 시작하지 못했습니다: {exc}", flush=True)
        print(f"{PORT}번 포트가 이미 사용 중인지 확인해 주세요.", flush=True)
        raise

    print("간단 게시판을 실행했습니다.", flush=True)
    print(f"브라우저 주소: http://{HOST}:{PORT}", flush=True)
    print(f"게시글 파일: {POSTS_FILE}", flush=True)
    print("종료하려면 이 터미널에서 Ctrl+C를 누르세요.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n게시판 서버를 종료합니다.", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
