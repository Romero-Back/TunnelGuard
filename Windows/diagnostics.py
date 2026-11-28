"""Local diagnostics. Only predefined events and numeric error codes are recorded."""

from collections import deque
from datetime import datetime, timezone
from enum import Enum
import http.client
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import re
import ssl
import subprocess
import threading


class Event(Enum):
    STARTING = "Запуск TunnelGuard"
    READY = "Окно готово"
    CLOSED = "TunnelGuard закрыт"
    STARTUP_FAILED = "Ошибка запуска TunnelGuard"
    ADMIN_REQUIRED = "Требуются права администратора"
    SETTINGS_INVALID = "Не удалось прочитать настройки"
    SETTINGS_SAVED = "Настройки сохранены"
    SETTINGS_FAILED = "Не удалось сохранить настройки"
    EXECUTABLE_INVALID = "Проверь выбор локального Claude.exe"
    VPN_INVALID = "Проверь индекс VPN и разрешённый публичный IPv4"
    ROUTE_FOUND = "Текущий маршрут IPv4 найден"
    ROUTE_UNAVAILABLE = "Не удалось определить маршрут IPv4"
    ROUTE_MISMATCH = "Маршрут IPv4 проходит через другой интерфейс"
    INTERFACE_CHANGED = "Выбранный интерфейс изменился"
    NETWORK_CHECK = "Проверка маршрута и IPv4"
    NETWORK_OK = "Маршрут и IPv4 подтверждены"
    NETWORK_FAILED = "Не удалось подтвердить выход VPN"
    EGRESS_MISMATCH = "Подтверждённый IPv4 не совпадает с настройками"
    WFP_BLOCKED = "Прямые соединения заблокированы WFP"
    WFP_BLOCK_FAILED = "Не удалось применить блокировку WFP"
    WFP_UNBLOCKED = "Блокировка WFP снята"
    WFP_UNBLOCK_FAILED = "Не удалось снять блокировку WFP"
    WFP_STATUS_FAILED = "Не удалось подтвердить блокировку WFP"
    WFP_PERMIT_FAILED = "Не удалось разрешить порт прокси"
    WFP_REVOKE_FAILED = "Не удалось закрыть разрешение WFP"
    PROCESS_CHECK_FAILED = "Не удалось проверить процессы Claude"
    PROCESS_RUNNING = "Закрой все процессы Claude перед запуском"
    LAUNCH_FAILED = "Не удалось запустить Claude под обычной учётной записью"
    PROCESS_WAIT_FAILED = "Не удалось получить состояние процесса Claude"
    PROCESS_EXIT_FAILED = "Claude завершился с ошибкой"
    SESSION_START = "Подготовка защищённого сеанса"
    SESSION_ACTIVE = "Защищённый сеанс запущен"
    SESSION_STOP = "Запрошена остановка"
    SESSION_CLOSED = "Прокси остановлен"
    UI_FAILED = "Ошибка интерфейса TunnelGuard"


class Failure(OSError):
    def __init__(self, event, code=None):
        super().__init__(event.value)
        self.event = event
        self.code = code


def error_details(error):
    """Use only numbers and fixed classifications, including for chained errors."""
    current = error
    for _ in range(6):
        if current is None:
            break
        if isinstance(current, ssl.SSLCertVerificationError):
            return "tls_certificate", current.verify_code
        if isinstance(current, TimeoutError):
            return "timeout", None
        if isinstance(current, Failure) and current.code is not None:
            return "windows", current.code
        if isinstance(current, subprocess.CalledProcessError):
            return "process_exit", current.returncode
        if isinstance(current, subprocess.TimeoutExpired):
            return "timeout", None
        if isinstance(current, ssl.SSLError):
            return "tls", current.errno
        if isinstance(current, http.client.HTTPException):
            return "http", None
        if isinstance(current, OSError):
            code = getattr(current, "winerror", None)
            if code is not None:
                return "windows", code
            if current.errno is not None:
                return "os", current.errno
        current = current.__cause__
    if isinstance(error, (ValueError, TypeError)):
        return "invalid_value", None
    return "failed", None


def safe_code(code):
    return code if type(code) is int and -(1 << 31) <= code <= 0xffffffff else None


ERROR_KINDS = {"tls_certificate", "timeout", "windows", "process_exit", "tls", "http", "os", "invalid_value", "failed"}


def release_version(resources):
    try:
        value = (resources / "version.txt").read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        return "dev"
    return value if re.fullmatch(r"[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}", value) else "dev"


class Journal:
    def __init__(self, folder, version):
        self.path = folder / "tunnelguard.jsonl"
        self.version = version
        self.entries = deque(maxlen=150)
        self.lock = threading.RLock()
        self.handler = None
        self.storage_failed = False
        try:
            folder.mkdir(parents=True, exist_ok=True)
            self.handler = RotatingFileHandler(self.path, maxBytes=128 * 1024, backupCount=2, encoding="utf-8")
            self.handler.handleError = self.storage_error
        except OSError:
            self.storage_failed = True

    def storage_error(self, _record):
        self.storage_failed = True

    def record(self, event, error=None):
        entry = {"utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "version": self.version, "event": event.name.lower()}
        if error is not None:
            kind, code = error_details(error)
            entry["error"] = kind
            if (code := safe_code(code)) is not None:
                entry["code"] = code
        with self.lock:
            self.entries.append(entry)
            if self.handler is not None:
                message = json.dumps(entry, ensure_ascii=True)
                level = logging.WARNING if error is not None else logging.INFO
                self.handler.handle(logging.LogRecord("tunnelguard", level, "", 0, message, (), None))

    def recent(self, limit):
        with self.lock:
            return list(self.entries)[-limit:][::-1]

    def export(self, destination):
        with self.lock:
            staging = Path(destination)
            log_paths = [self.path.with_name(f"{self.path.name}.{index}") for index in (2, 1)] + [self.path]
            if any(staging.resolve() == path.resolve() for path in log_paths):
                raise OSError("Choose a separate directory or filename")
            entries = []
            for path in log_paths:
                try:
                    with path.open(encoding="utf-8", errors="replace") as source:
                        for line in source:
                            entry = read_entry(line)
                            if entry is not None:
                                entries.append(entry)
                except OSError:
                    continue
            if self.storage_failed or not entries:
                entries.extend(entry for entry in self.entries if entry not in entries)
            with staging.open("w", encoding="utf-8") as target:
                for entry in entries:
                    target.write(json.dumps(entry, ensure_ascii=True) + "\n")

    def close(self):
        if self.handler is not None:
            self.handler.close()


def read_entry(line):
    """Validate old entries before including them in an exported report."""
    try:
        value = json.loads(line)
        timestamp, version, event = value["utc"], value["version"], value["event"]
        if (not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", timestamp)
                or not re.fullmatch(r"dev|[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}", version)
                or Event[event.upper()].name.lower() != event):
            return None
        entry = {"utc": timestamp, "version": version, "event": event}
        if value.get("error") in ERROR_KINDS:
            entry["error"] = value["error"]
            if (code := safe_code(value.get("code"))) is not None:
                entry["code"] = code
        return entry
    except (ValueError, TypeError, KeyError, AttributeError):
        return None
