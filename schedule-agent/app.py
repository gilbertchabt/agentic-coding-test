from __future__ import annotations

import json
import logging
import sys
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
DATA_FILE = DATA_DIR / "schedules.json"
PAGE_FILE = ROOT / "static" / "index.html"
LOG_DIR = ROOT / "logs"
LOG_FILE = LOG_DIR / "schedule-agent.log"
HOST = "127.0.0.1"
PORT = 8000

LOG_DIR.mkdir(exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
    ],
    force=True,
)
logger = logging.getLogger("schedule_agent")


def read_schedules() -> list[dict]:
    logger.info("DATA_READ_START path=%s", DATA_FILE)
    DATA_DIR.mkdir(exist_ok=True)
    if not DATA_FILE.exists():
        logger.warning("DATA_FILE_MISSING creating_empty_file path=%s", DATA_FILE)
        DATA_FILE.write_text("[]\n", encoding="utf-8")
    try:
        value = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        logger.exception("DATA_READ_INVALID_JSON path=%s", DATA_FILE)
        raise ValueError("일정 파일의 JSON 형식이 올바르지 않습니다.") from exc
    if not isinstance(value, list):
        logger.error("DATA_READ_INVALID_SHAPE path=%s type=%s", DATA_FILE, type(value).__name__)
        raise ValueError("일정 파일은 목록 형식이어야 합니다.")
    logger.info("DATA_READ_OK count=%d path=%s", len(value), DATA_FILE)
    return value


def write_schedules(schedules: list[dict]) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    temporary_file = DATA_FILE.with_suffix(".tmp")
    logger.info(
        "DATA_WRITE_START count=%d temp_path=%s target_path=%s",
        len(schedules), temporary_file, DATA_FILE,
    )
    temporary_file.write_text(
        json.dumps(schedules, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_file.replace(DATA_FILE)
    logger.info(
        "DATA_WRITE_OK count=%d bytes=%d path=%s",
        len(schedules), DATA_FILE.stat().st_size, DATA_FILE,
    )


class ScheduleHandler(BaseHTTPRequestHandler):
    def begin_request(self, method: str) -> tuple[str, float]:
        request_id = uuid4().hex[:8]
        started = time.perf_counter()
        logger.info(
            "REQUEST_START id=%s method=%s path=%s client=%s:%s content_length=%s",
            request_id,
            method,
            urlparse(self.path).path,
            self.client_address[0],
            self.client_address[1],
            self.headers.get("Content-Length", "0"),
        )
        return request_id, started

    def finish_request_log(self, request_id: str, started: float, result: str) -> None:
        elapsed_ms = (time.perf_counter() - started) * 1000
        logger.info(
            "REQUEST_DONE id=%s result=%s elapsed_ms=%.1f",
            request_id, result, elapsed_ms,
        )

    def send_json(self, status: int, value: object) -> None:
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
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
            raise ValueError("요청 내용을 읽을 수 없습니다.") from exc
        if not isinstance(value, dict):
            raise ValueError("요청 내용은 객체 형식이어야 합니다.")
        return value

    def do_GET(self) -> None:
        request_id, started = self.begin_request("GET")
        path = urlparse(self.path).path
        if path == "/":
            try:
                logger.info("PAGE_READ_START id=%s path=%s", request_id, PAGE_FILE)
                body = PAGE_FILE.read_bytes()
                logger.info("PAGE_READ_OK id=%s bytes=%d", request_id, len(body))
            except OSError:
                logger.exception("PAGE_READ_FAILED id=%s path=%s", request_id, PAGE_FILE)
                self.send_error(500, "화면 파일을 찾을 수 없습니다.")
                self.finish_request_log(request_id, started, "page_read_failed")
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            self.finish_request_log(request_id, started, "page_ok")
            return

        if path == "/api/schedules":
            try:
                schedules = read_schedules()
            except ValueError as exc:
                logger.exception("SCHEDULE_LIST_FAILED id=%s", request_id)
                self.send_json(500, {"error": str(exc)})
                self.finish_request_log(request_id, started, "list_failed")
                return
            schedules.sort(key=lambda item: (item.get("date", ""), item.get("time", "")))
            self.send_json(200, schedules)
            logger.info("SCHEDULE_LIST_OK id=%s count=%d", request_id, len(schedules))
            self.finish_request_log(request_id, started, "list_ok")
            return

        if path == "/health":
            self.send_json(200, {
                "status": "ok",
                "data_file": str(DATA_FILE),
                "data_file_exists": DATA_FILE.exists(),
            })
            logger.info("HEALTH_CHECK_OK id=%s data_file_exists=%s", request_id, DATA_FILE.exists())
            self.finish_request_log(request_id, started, "health_ok")
            return

        self.send_json(404, {"error": "요청한 주소를 찾을 수 없습니다."})
        logger.warning("ROUTE_NOT_FOUND id=%s path=%s", request_id, path)
        self.finish_request_log(request_id, started, "not_found")

    def do_POST(self) -> None:
        request_id, started = self.begin_request("POST")
        path = urlparse(self.path).path
        if path != "/api/schedules":
            self.send_json(404, {"error": "요청한 주소를 찾을 수 없습니다."})
            logger.warning("ROUTE_NOT_FOUND id=%s path=%s", request_id, path)
            self.finish_request_log(request_id, started, "not_found")
            return
        try:
            payload = self.read_json_body()
            logger.info(
                "SCHEDULE_CREATE_VALIDATION_START id=%s title_length=%d note_length=%d date=%s time=%s",
                request_id,
                len(str(payload.get("title", "")).strip()),
                len(str(payload.get("note", "")).strip()),
                payload.get("date", ""),
                payload.get("time", ""),
            )
            title = str(payload.get("title", "")).strip()
            date = str(payload.get("date", "")).strip()
            time = str(payload.get("time", "")).strip()
            note = str(payload.get("note", "")).strip()
            if not title:
                raise ValueError("일정 이름을 입력해 주세요.")
            if len(title) > 100:
                raise ValueError("일정 이름은 100자 이내로 입력해 주세요.")
            try:
                datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
            except ValueError as exc:
                raise ValueError("날짜와 시간을 다시 확인해 주세요.") from exc
            if len(note) > 500:
                raise ValueError("메모는 500자 이내로 입력해 주세요.")
            schedules = read_schedules()
            schedule = {
                "id": str(uuid4()),
                "title": title,
                "date": date,
                "time": time,
                "note": note,
            }
            schedules.append(schedule)
            write_schedules(schedules)
        except ValueError as exc:
            logger.warning("SCHEDULE_CREATE_REJECTED id=%s reason=%s", request_id, exc)
            self.send_json(400, {"error": str(exc)})
            self.finish_request_log(request_id, started, "validation_failed")
            return
        except OSError as exc:
            logger.exception("SCHEDULE_CREATE_FILE_ERROR id=%s path=%s", request_id, DATA_FILE)
            self.send_json(500, {"error": f"일정을 파일에 저장하지 못했습니다: {exc}"})
            self.finish_request_log(request_id, started, "file_write_failed")
            return
        except Exception:
            logger.exception("SCHEDULE_CREATE_UNEXPECTED_ERROR id=%s", request_id)
            self.send_json(500, {"error": "일정을 저장하는 중 서버 오류가 발생했습니다. 터미널 로그를 확인해 주세요."})
            self.finish_request_log(request_id, started, "unexpected_error")
            return
        self.send_json(201, schedule)
        logger.info("SCHEDULE_CREATE_OK id=%s schedule_id=%s", request_id, schedule["id"])
        self.finish_request_log(request_id, started, "created")

    def do_DELETE(self) -> None:
        request_id, started = self.begin_request("DELETE")
        parts = urlparse(self.path).path.strip("/").split("/")
        if len(parts) != 3 or parts[:2] != ["api", "schedules"]:
            self.send_json(404, {"error": "요청한 주소를 찾을 수 없습니다."})
            logger.warning("ROUTE_NOT_FOUND id=%s path=%s", request_id, urlparse(self.path).path)
            self.finish_request_log(request_id, started, "not_found")
            return
        schedule_id = parts[2]
        try:
            schedules = read_schedules()
            remaining = [item for item in schedules if item.get("id") != schedule_id]
            if len(remaining) == len(schedules):
                self.send_json(404, {"error": "일정을 찾을 수 없습니다."})
                logger.warning("SCHEDULE_DELETE_NOT_FOUND id=%s schedule_id=%s", request_id, schedule_id)
                self.finish_request_log(request_id, started, "schedule_not_found")
                return
            write_schedules(remaining)
        except ValueError as exc:
            logger.exception("SCHEDULE_DELETE_DATA_ERROR id=%s", request_id)
            self.send_json(500, {"error": str(exc)})
            self.finish_request_log(request_id, started, "data_error")
            return
        except OSError as exc:
            logger.exception("SCHEDULE_DELETE_FILE_ERROR id=%s path=%s", request_id, DATA_FILE)
            self.send_json(500, {"error": f"일정을 파일에서 삭제하지 못했습니다: {exc}"})
            self.finish_request_log(request_id, started, "file_write_failed")
            return
        self.send_json(200, {"deleted": True})
        logger.info("SCHEDULE_DELETE_OK id=%s schedule_id=%s", request_id, schedule_id)
        self.finish_request_log(request_id, started, "deleted")

    def log_message(self, format: str, *args: object) -> None:
        logger.info("HTTP %s:%s %s", self.client_address[0], self.client_address[1], format % args)


def main() -> None:
    logger.info("STARTUP_BEGIN python=%s version=%s", sys.executable, sys.version.split()[0])
    logger.info(
        "STARTUP_PATHS root=%s data_file=%s page_file=%s log_file=%s",
        ROOT, DATA_FILE, PAGE_FILE, LOG_FILE,
    )
    logger.info("STARTUP_NETWORK host=%s port=%d", HOST, PORT)
    DATA_DIR.mkdir(exist_ok=True)
    if not DATA_FILE.exists():
        write_schedules([])
    try:
        server = ThreadingHTTPServer((HOST, PORT), ScheduleHandler)
    except OSError:
        logger.exception(
            "STARTUP_BIND_FAILED host=%s port=%d. 포트 사용 여부와 권한을 확인하세요.",
            HOST, PORT,
        )
        raise
    logger.info("STARTUP_READY url=http://%s:%d", HOST, PORT)
    logger.info("STARTUP_DATA_FILE path=%s", DATA_FILE)
    logger.info("STARTUP_STOP_HINT Press Ctrl+C in this terminal to stop the server")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("SHUTDOWN_REQUESTED keyboard_interrupt=true")
    finally:
        server.server_close()
        logger.info("SHUTDOWN_COMPLETE")


if __name__ == "__main__":
    main()
