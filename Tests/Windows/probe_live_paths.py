"""Exercise the released native paths on an isolated Windows runner."""
import ctypes
from ctypes import wintypes
import ipaddress
from pathlib import Path
import socket
import subprocess
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'Windows'))
from tunnelguard_windows import Firewall, WindowsProxy, WAIT_TIMEOUT, guard


def check(dll, probe):
    firewall = Firewall(dll)
    loopback = ipaddress.IPv4Address('127.0.0.1')
    allowed = ipaddress.IPv4Address('192.0.2.1')
    other = ipaddress.IPv4Address('192.0.2.2')
    vpn = WindowsProxy(firewall, firewall.route_index(loopback), allowed)
    with socket.socket() as listener:
        listener.bind((str(loopback), 0))
        listener.listen(2)
        listener.settimeout(3)

        def synthetic_egress(tunnel, _version, _tls):
            client, _ = vpn.connect_bound(loopback, listener.getsockname()[1], tunnel)
            with client, listener.accept()[0] as peer:
                peer.settimeout(3)
                client.sendall(b'probe')
                assert peer.recv(5) == b'probe'
            return allowed, allowed

        with patch.object(guard, 'DOH_ADDRESSES', (loopback,)), patch.object(guard, 'observe_egress', synthetic_egress):
            vpn.preflight()
        with patch.object(guard, 'DOH_ADDRESSES', (loopback,)), patch.object(guard, 'observe_egress', return_value=(allowed, other)):
            try:
                WindowsProxy(firewall, vpn.index, allowed).preflight()
            except guard.EgressMismatch:
                pass
            else:
                raise AssertionError('Disagreeing egress observations were accepted')
    print('PASS: real Windows socket bound by interface; synthetic agreeing and disagreeing egress observations')

    process = wintypes.HANDLE()
    command = ctypes.create_unicode_buffer(subprocess.list2cmdline([str(probe)]))
    result = firewall.launch(str(probe), command, ctypes.byref(process))
    if result in (5, 1168, 1314):
        print(f'Native launch refused on this runner with 0x{result:08X}; no unprivileged interactive launch verified')
        return
    firewall.require(result, 'launch the disposable process')
    try:
        assert firewall.kernel.WaitForSingleObject(process, 5000) != WAIT_TIMEOUT
        code = wintypes.DWORD()
        assert firewall.kernel.GetExitCodeProcess(process, ctypes.byref(code))
        assert code.value == 2
    finally:
        firewall.kernel.CloseHandle(process)
    print('PASS: tg_launch starts the disposable executable and preserves its exit code')


if __name__ == '__main__':
    check(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
