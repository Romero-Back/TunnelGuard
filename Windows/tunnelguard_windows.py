"""A Windows pilot for one explicitly selected Claude Desktop executable."""

import ctypes
from ctypes import wintypes
import importlib.util
import ipaddress
import json
import os
from pathlib import Path
import queue
import socket
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

from dashboard import Dashboard, PAGES
from diagnostics import Event, Failure, Journal, error_details, release_version, safe_code

if getattr(sys, "frozen", False):
    import tunnelguard_runner as guard
    RESOURCES = Path(sys._MEIPASS)
else:
    RESOURCES = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location(
        "tunnelguard_runner", RESOURCES.parent / "Scripts/tunnelguard-run.py")
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)

IP_UNICAST_IF = 31
WINDOWS_VERSION = release_version(RESOURCES)
WAIT_TIMEOUT = 0x102
WAIT_FAILED = 0xffffffff
ALREADY_EXISTS = 183
FILTER_NOT_FOUND = 0x80320003


class Firewall:
    def __init__(self, file):
        self.dll = ctypes.WinDLL(str(file))
        self.kernel = kernel_api()
        self.kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        self.kernel.WaitForSingleObject.restype = wintypes.DWORD
        self.kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        self.kernel.GetExitCodeProcess.restype = wintypes.BOOL
        pointer = ctypes.POINTER(wintypes.HANDLE)
        word = wintypes.LPWSTR
        number = wintypes.ULONG
        signatures = {
            "lock": [word], "status": [word], "unlock": [],
            "allow": [word, ctypes.c_uint16, pointer], "close": [wintypes.HANDLE],
            "route": [word, ctypes.POINTER(number)],
            "interface": [number, ctypes.POINTER(ctypes.c_uint64)],
            "interface_name": [number, word, ctypes.c_size_t],
            "launch": [word, word, pointer], "app_running": [word, ctypes.POINTER(wintypes.BOOL)],
        }
        for name, args in signatures.items():
            function = getattr(self.dll, "tg_" + name)
            function.argtypes = args
            function.restype = wintypes.DWORD
            setattr(self, name, function)

    @staticmethod
    def require(result, description):
        if result:
            raise OSError(f"{description} (Windows 0x{result:08X})")

    @staticmethod
    def require_ok(result, event):
        if result:
            raise Failure(event, result)

    def route_index(self, address):
        result = wintypes.ULONG()
        self.require_ok(self.route(str(address), ctypes.byref(result)), Event.ROUTE_UNAVAILABLE)
        return result.value

    def interface_id(self, index):
        result = ctypes.c_uint64()
        self.require_ok(self.interface(index, ctypes.byref(result)), Event.INTERFACE_CHANGED)
        return result.value

    def process_active(self, process):
        result = self.kernel.WaitForSingleObject(process, 0)
        if result == WAIT_TIMEOUT:
            return True
        if result != 0:
            code = ctypes.get_last_error() if result == WAIT_FAILED else result
            raise Failure(Event.PROCESS_WAIT_FAILED, code)
        code = wintypes.DWORD()
        if not self.kernel.GetExitCodeProcess(process, ctypes.byref(code)):
            raise Failure(Event.PROCESS_WAIT_FAILED, ctypes.get_last_error())
        self.require_ok(code.value, Event.PROCESS_EXIT_FAILED)
        return False

    def ensure_closed(self, executable):
        running = wintypes.BOOL()
        self.require_ok(self.app_running(executable.name, ctypes.byref(running)), Event.PROCESS_CHECK_FAILED)
        if running.value:
            raise Failure(Event.PROCESS_RUNNING)


def kernel_api():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    return kernel


class WindowsProxy:
    def __init__(self, firewall, index, expected):
        self.firewall = firewall
        self.index = index
        self.identity = firewall.interface_id(index)
        self.stopped = threading.Event()
        self.policy = guard.EgressPolicy([expected], access_check=self.require_active)

    def require_active(self):
        if self.stopped.is_set():
            raise OSError("Прокси остановлен")

    def tunnel(self):
        self.require_active()
        if self.firewall.interface_id(self.index) != self.identity:
            raise Failure(Event.INTERFACE_CHANGED)
        return self.identity, self.index

    def verify_route(self, address, expected):
        if address.version != 4 or self.tunnel() != expected or self.firewall.route_index(address) != self.index:
            raise Failure(Event.ROUTE_MISMATCH)

    def connect_bound(self, address, port, tunnel=None):
        tunnel = self.tunnel() if tunnel is None else tunnel
        self.verify_route(address, tunnel)
        connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            connection.settimeout(guard.TIMEOUT)
            connection.setsockopt(socket.IPPROTO_IP, IP_UNICAST_IF, struct.pack("!I", self.index))
            connection.connect((str(address), port))
            self.verify_route(address, tunnel)
        except BaseException:
            connection.close()
            raise
        return connection, tunnel

    def preflight(self):
        guard.v2pro_interface = self.tunnel
        guard.verify_route = self.verify_route
        guard.connect_bound = self.connect_bound
        self.verify_route(guard.DOH_ADDRESSES[0], self.tunnel())
        self.policy.authorize(self.tunnel(), 4, ssl.create_default_context())


def configured_executable(value):
    raw = Path(value).expanduser()
    if not raw.is_absolute() or str(raw).startswith("\\\\"):
        raise Failure(Event.EXECUTABLE_INVALID)
    path = raw.resolve(strict=True)
    if not path.is_file() or path.name.casefold() != "claude.exe" or str(path).startswith("\\\\"):
        raise Failure(Event.EXECUTABLE_INVALID)
    return path


class App(tk.Tk):
    def __init__(self, firewall, settings, journal):
        super().__init__()
        self.title(f"TunnelGuard · Windows Preview {WINDOWS_VERSION}")
        self.iconbitmap(default=str(RESOURCES / "TunnelGuard.ico"))
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.firewall = firewall
        self.settings = settings
        self.journal = journal
        self.events = queue.Queue()
        self.busy = False
        self.closing = False
        self.stop = threading.Event()
        self.detected_index = None
        self.saved = self.load_settings()
        self.executable = tk.StringVar(value=self.saved.get("executable", ""))
        self.index = tk.StringVar(value=self.saved.get("interface", ""))
        self.expected = tk.StringVar(value=self.saved.get("ipv4", ""))
        self.heading = tk.StringVar(value="Проверь настройки защиты")
        self.status = tk.StringVar(value="Укажи Claude.exe и параметры VPN в разделе «Настройки».")
        self.route_state = tk.StringVar(value="Текущий маршрут ещё не проверялся")
        self.network_state = tk.StringVar(value="Требуется проверка")
        self.filter_state = tk.StringVar(value="Блокировка WFP не подтверждена")
        self.journal_state = tk.StringVar()
        self.restore_filter_status()
        self.executable.trace_add("write", self.executable_changed)
        self.index.trace_add("write", self.network_changed)
        self.expected.trace_add("write", self.network_changed)
        mode = self.saved.get("mode") == "simple"
        appearance = self.saved.get("appearance", "system")
        self.dashboard = Dashboard(self, "simple" if mode else "expert",
                                   appearance if appearance in ("light", "dark") else "system")
        self.record(Event.READY)
        self.after(100, self.poll)

    def load_settings(self):
        try:
            saved = json.loads(self.settings.read_text(encoding="utf-8"))
            if not isinstance(saved, dict):
                raise ValueError
            return {key: value for key, value in saved.items() if isinstance(value, str)}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as error:
            self.journal.record(Event.SETTINGS_INVALID, error)
            return {}

    def persist(self, **changes):
        pending = self.settings.with_suffix(".tmp")
        updated = {**self.saved, **changes}
        try:
            self.settings.parent.mkdir(parents=True, exist_ok=True)
            pending.write_text(json.dumps(updated), encoding="utf-8")
            pending.replace(self.settings)
        except OSError as error:
            raise Failure(Event.SETTINGS_FAILED) from error
        self.saved = updated

    def record(self, event, error=None):
        self.journal.record(event, error)
        self.dashboard.refresh_journal()
        if self.journal.storage_failed:
            self.journal_state.set("Запись на диск недоступна. События этого сеанса можно сохранить вручную.")

    def set_status(self, event, error=None, *, heading=None, detail=None):
        if heading is not None:
            self.heading.set(heading)
        self.record(event, error)
        self.status.set(detail or event.value + ".")

    def show_failure(self, fallback, error):
        event = error.event if isinstance(error, Failure) else fallback
        detail = event.value
        kind, code = error_details(error)
        code = safe_code(code)
        if code is not None:
            detail += f" (0x{code & 0xffffffff:08X})"
        if event == Event.WFP_BLOCK_FAILED and code == ALREADY_EXISTS:
            detail += ". Уже есть правила для другого файла. Закрой Claude перед сменой защищаемого файла"
        if event == Event.LAUNCH_FAILED and code in (5, 1168, 1314):
            detail += ". Открой TunnelGuard из рабочего стола той же учётной записи, где установлен Claude"
        if kind == "tls_certificate":
            detail += ". Проверка сертификата контрольного HTTPS-сервиса не пройдена"
        if kind == "timeout":
            detail += ". Истекло время ожидания"
        self.set_status(event, error, heading="Требуется внимание", detail=detail + ".")

    def report_callback_exception(self, _type, value, _traceback):
        self.show_failure(Event.UI_FAILED, value)

    def network_changed(self, *_):
        self.network_state.set("Требуется проверка")
        self.heading.set("Проверь настройки защиты")

    def executable_changed(self, *_):
        self.filter_state.set("Блокировка WFP не подтверждена")
        self.heading.set("Проверь настройки защиты")

    def restore_filter_status(self):
        if not self.executable.get():
            return
        try:
            executable = configured_executable(self.executable.get())
            self.firewall.require_ok(self.firewall.status(str(executable)), Event.WFP_STATUS_FAILED)
        except (OSError, ValueError, RuntimeError) as error:
            if not isinstance(error, Failure) or error.code != FILTER_NOT_FOUND:
                self.journal.record(Event.WFP_STATUS_FAILED, error)
        else:
            self.filter_state.set("Выбранный файл заблокирован WFP")
            self.journal.record(Event.WFP_BLOCKED)

    def toggle_mode(self):
        mode = "expert" if self.dashboard.mode == "simple" else "simple"
        if mode == "simple":
            self.dashboard.expert_geometry = self.geometry()
        self.dashboard.mode = mode
        self.dashboard.view()
        self.save_appearance(mode=mode)

    def set_appearance(self, theme):
        self.dashboard.appearance = theme
        self.dashboard.view()
        self.save_appearance(appearance=theme)

    def save_appearance(self, **changes):
        try:
            self.persist(**changes)
        except OSError as error:
            self.show_failure(Event.SETTINGS_FAILED, error)

    def browse(self):
        if self.busy:
            return
        result = filedialog.askopenfilename(parent=self, filetypes=[("Claude.exe", "Claude.exe"), ("EXE", "*.exe")])
        if result:
            self.executable.set(result)

    def detect_route(self):
        if self.busy:
            return
        self.detected_index = None
        try:
            index = self.firewall.route_index(guard.DOH_ADDRESSES[0])
            alias = ctypes.create_unicode_buffer(257)
            self.firewall.require_ok(self.firewall.interface_name(index, alias, len(alias)), Event.ROUTE_UNAVAILABLE)
        except OSError as error:
            self.route_state.set("Маршрут недоступен")
            self.show_failure(Event.ROUTE_UNAVAILABLE, error)
        else:
            self.detected_index = index
            self.route_state.set(f"{alias.value} · индекс {index}")
            self.set_status(Event.ROUTE_FOUND, detail="Сверь найденный интерфейс с именем адаптера VPN.")
        self.dashboard.refresh()

    def use_route(self):
        if self.busy or self.detected_index is None:
            return
        self.index.set(str(self.detected_index))

    def network_parameters(self):
        try:
            index = int(self.index.get())
            expected = ipaddress.IPv4Address(self.expected.get().strip())
        except ValueError as error:
            raise Failure(Event.VPN_INVALID) from error
        if not 1 <= index <= 0xffffffff or not guard.public_address(expected):
            raise Failure(Event.VPN_INVALID)
        return index, expected

    def save_vpn(self):
        if self.busy:
            return
        try:
            index, expected = self.network_parameters()
            self.persist(interface=str(index), ipv4=str(expected))
        except OSError as error:
            self.show_failure(Event.SETTINGS_FAILED, error)
        else:
            self.set_status(Event.SETTINGS_SAVED)

    def apply_block(self, executable):
        self.firewall.require_ok(self.firewall.lock(str(executable)), Event.WFP_BLOCK_FAILED)
        self.firewall.require_ok(self.firewall.status(str(executable)), Event.WFP_STATUS_FAILED)
        self.filter_state.set("Выбранный файл заблокирован WFP")
        self.record(Event.WFP_BLOCKED)

    def block(self):
        if self.busy:
            return
        try:
            executable = configured_executable(self.executable.get())
            self.apply_block(executable)
            self.persist(executable=str(executable))
        except (OSError, ValueError, RuntimeError) as error:
            self.show_failure(Event.EXECUTABLE_INVALID, error)
        else:
            self.status.set(Event.WFP_BLOCKED.value + ".")

    def unblock(self):
        if self.busy or not messagebox.askyesno("TunnelGuard", "Разрешить прямые соединения для ранее выбранного файла?", parent=self):
            return
        try:
            self.firewall.require_ok(self.firewall.unlock(), Event.WFP_UNBLOCK_FAILED)
        except OSError as error:
            self.show_failure(Event.WFP_UNBLOCK_FAILED, error)
        else:
            self.filter_state.set("Блокировка WFP снята")
            self.set_status(Event.WFP_UNBLOCKED, heading="Защита требует настройки")

    def begin(self, event, operation, arguments):
        self.busy = True
        self.stop.clear()
        self.last_error = None
        self.network_state.set("Проверка…")
        self.set_status(event, heading="Проверяем защиту")
        self.dashboard.refresh()
        worker = threading.Thread(target=self.run_operation, args=(operation, arguments))
        worker.start()

    def run_operation(self, operation, arguments):
        try:
            operation(*arguments)
        except Exception as error:
            if not self.stop.is_set() or isinstance(error, Failure):
                self.events.put(("failed", error))
        finally:
            self.events.put(("finished", None))

    def check_network(self):
        if self.busy:
            return
        try:
            index, expected = self.network_parameters()
        except OSError as error:
            self.show_failure(Event.VPN_INVALID, error)
            return
        self.begin(Event.NETWORK_CHECK, self.verify, (index, expected))

    def check_vpn(self, index, expected, *, cancel_check=False):
        vpn = WindowsProxy(self.firewall, index, expected)
        if cancel_check:
            vpn.stopped = self.stop
        try:
            vpn.preflight()
        except guard.EgressMismatch as error:
            raise Failure(Event.EGRESS_MISMATCH) from error
        except OSError as error:
            cause = error.__cause__
            if isinstance(cause, Failure):
                raise cause from None
            raise
        self.events.put(("network_ok", None))
        return vpn

    def verify(self, index, expected):
        self.check_vpn(index, expected, cancel_check=True)

    def start(self):
        if self.busy:
            return
        try:
            executable = configured_executable(self.executable.get())
            index, expected = self.network_parameters()
            self.apply_block(executable)
            self.persist(executable=str(executable), interface=str(index), ipv4=str(expected))
        except (OSError, ValueError, RuntimeError) as error:
            self.show_failure(Event.EXECUTABLE_INVALID, error)
            return
        profile = self.settings.parent / "PreviewProfile"
        self.begin(Event.SESSION_START, self.session, (executable, index, expected, profile))

    def revoke_permit(self, permit):
        code = self.firewall.close(permit)
        if code:
            error = Failure(Event.WFP_REVOKE_FAILED, code)
            if self.firewall.close(permit):
                # Keep the socket bound until process exit removes the dynamic WFP session.
                try:
                    self.journal.record(error.event, error)
                finally:
                    os._exit(1)
            raise error

    def session(self, executable, index, expected, profile):
        process = wintypes.HANDLE()
        permit = wintypes.HANDLE()
        try:
            self.firewall.ensure_closed(executable)
            vpn = self.check_vpn(index, expected)
            with guard.proxy_server(vpn.policy) as server:
                try:
                    self.firewall.ensure_closed(executable)
                    if self.stop.is_set():
                        return
                    port = server.server_address[1]
                    self.firewall.require_ok(self.firewall.allow(str(executable), port, ctypes.byref(permit)),
                                             Event.WFP_PERMIT_FAILED)
                    if self.stop.is_set():
                        return
                    args = [str(executable), f"--user-data-dir={profile}", f"--proxy-server=http://127.0.0.1:{port}",
                            "--proxy-bypass-list=<-loopback>", "--disable-quic",
                            "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost"]
                    command = ctypes.create_unicode_buffer(subprocess.list2cmdline(args))
                    self.firewall.require_ok(self.firewall.launch(str(executable), command, ctypes.byref(process)),
                                             Event.LAUNCH_FAILED)
                    self.events.put(("active", None))
                    while not self.stop.wait(0.5):
                        if not self.firewall.process_active(process):
                            break
                        self.firewall.require_ok(self.firewall.status(str(executable)), Event.WFP_STATUS_FAILED)
                        vpn.verify_route(guard.DOH_ADDRESSES[0], vpn.tunnel())
                finally:
                    vpn.stopped.set()
                    if permit:
                        self.revoke_permit(permit)
        finally:
            if process:
                self.firewall.kernel.CloseHandle(process)
        self.events.put(("closed", None))

    def poll(self):
        while not self.events.empty():
            kind, payload = self.events.get_nowait()
            if kind == "network_ok":
                self.network_state.set("IPv4 подтверждён при проверке")
                self.set_status(Event.NETWORK_OK, heading="Выход VPN подтверждён")
            elif kind == "active":
                self.set_status(Event.SESSION_ACTIVE, heading="Защищённый сеанс активен",
                                detail="Для выбранного файла разрешён только локальный TCP-порт проверенного прокси.")
            elif kind == "closed":
                self.set_status(Event.SESSION_CLOSED, heading="Защищённый сеанс завершён")
            elif kind == "failed":
                self.last_error = payload
                self.network_state.set("Требуется проверка")
                if isinstance(payload, Failure) and payload.event == Event.WFP_STATUS_FAILED:
                    self.filter_state.set("Блокировка WFP не подтверждена")
                self.show_failure(Event.NETWORK_FAILED, payload)
            elif kind == "finished":
                if self.stop.is_set() and self.last_error is None and self.heading.get() != "Защищённый сеанс завершён":
                    self.set_status(Event.SESSION_CLOSED, heading="Операция остановлена")
                    self.network_state.set("Требуется проверка")
                self.busy = False
                self.dashboard.refresh()
        if self.closing and not self.busy:
            self.destroy()
        else:
            self.after(100, self.poll)

    def export_journal(self):
        path = filedialog.asksaveasfilename(parent=self, title="Сохранить журнал TunnelGuard", defaultextension=".jsonl",
                                            initialfile="TunnelGuard-diagnostics.jsonl", filetypes=[("Журнал JSONL", "*.jsonl")])
        if path:
            try:
                self.journal.export(path)
            except OSError:
                messagebox.showerror("TunnelGuard", "Не удалось сохранить журнал. Выбери доступный каталог и новое имя файла.", parent=self)
            else:
                self.journal_state.set("Журнал сохранён.")

    def request_stop(self):
        if self.busy and not self.stop.is_set():
            self.stop.set()
            self.set_status(Event.SESSION_STOP)

    def close(self):
        self.closing = True
        self.request_stop()
        self.dashboard.refresh()


def smoke_test(dll=RESOURCES / "tunnelguard_wfp.dll"):
    firewall = Firewall(dll)
    firewall.route_index(ipaddress.IPv4Address("127.0.0.1"))
    firewall.ensure_closed(Path("tunnelguard-ci-missing-probe.exe"))
    try:
        firewall.ensure_closed(Path(sys.executable))
    except Failure as error:
        assert error.event == Event.PROCESS_RUNNING
    else:
        raise AssertionError("Process enumeration did not find the running executable")
    with tempfile.TemporaryDirectory(prefix="TunnelGuard CI ") as folder:
        root = Path(folder)
        journal = Journal(root / "Logs", WINDOWS_VERSION)
        settings = root / "windows-preview.json"
        settings.write_text("[]", encoding="utf-8")
        try:
            app = App(firewall, settings, journal)
            # Make callback errors fail this verification instead of becoming journal entries.
            def fail_callback(_type, error, _traceback):
                raise error
            app.report_callback_exception = fail_callback
            for page in PAGES:
                app.dashboard.view(page)
                app.update()
            app.toggle_mode()
            app.update()
            app.toggle_mode()
            app.set_appearance("dark")
            app.dashboard.view("Главная")
            app.update()
            app.check_network()  # Blank settings must fail without opening a network socket.
            output = root / "export.jsonl"
            journal.export(output)
            exported = [json.loads(line)["event"] for line in output.read_text(encoding="utf-8").splitlines()]
            assert {"settings_invalid", "ready", "vpn_invalid"}.issubset(exported)
            assert not journal.storage_failed
            app.destroy()
        finally:
            journal.close()


def startup_message(message):
    ctypes.windll.user32.MessageBoxW(None, message, "TunnelGuard", 0x10)


def main():
    if sys.argv[1:] == ["--self-test"]:
        try:
            smoke_test()
        except Exception:
            return 1
        return 0

    folder = Path(os.environ["LOCALAPPDATA"]) / "TunnelGuard"
    kernel = kernel_api()
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CreateMutexW.restype = wintypes.HANDLE
    ctypes.set_last_error(0)
    instance = kernel.CreateMutexW(None, False, "Local\\TunnelGuardWindowsPreview")
    mutex_error = ctypes.get_last_error()
    if instance and mutex_error == ALREADY_EXISTS:
        kernel.CloseHandle(instance)
        startup_message("TunnelGuard уже открыт в этом сеансе Windows.")
        return 1

    journal = Journal(folder / "Logs", WINDOWS_VERSION)
    journal.record(Event.STARTING)
    try:
        if not instance:
            raise Failure(Event.STARTUP_FAILED, mutex_error)
        if not ctypes.windll.shell32.IsUserAnAdmin():
            raise Failure(Event.ADMIN_REQUIRED)
        firewall = Firewall(RESOURCES / "tunnelguard_wfp.dll")
        app = App(firewall, folder / "windows-preview.json", journal)
        app.mainloop()
        journal.record(Event.CLOSED)
    except Exception as error:
        event = error.event if isinstance(error, Failure) else Event.STARTUP_FAILED
        journal.record(event, error)
        message = event.value + "."
        _, code = error_details(error)
        if (code := safe_code(code)) is not None:
            message += f" Код 0x{code & 0xffffffff:08X}."
        if not journal.storage_failed:
            message += "\n\nЖурнал: %LOCALAPPDATA%\\TunnelGuard\\Logs\\tunnelguard.jsonl"
        startup_message(message)
        return 1
    finally:
        journal.close()
        if instance:
            kernel.CloseHandle(instance)
    return 0


if __name__ == "__main__":
    sys.exit(main())
