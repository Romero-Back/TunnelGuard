# TunnelGuard

TunnelGuard is a free app for people who use Claude over a VPN and want to prevent accidental connections over their regular network. On macOS, it checks the VPN and its public IP before starting Claude Desktop or Claude Code. If a check fails, TunnelGuard blocks the launch. An experimental Windows build is available.

[Download for macOS](https://github.com/Romero-Back/TunnelGuard/releases/latest) · [Download Windows Preview](https://github.com/Romero-Back/TunnelGuard/releases/tag/windows-v0.1.2) · [Read in Russian](README.md)

| Platform | What you can run |
| --- | --- |
| **macOS 13+ · Apple Silicon** | The installed Claude Desktop with your regular profile, or Claude Code in Terminal. Setting up protection for Desktop requires administrator approval. |
| **Windows 11 x64 · Preview** | A selected `Claude.exe` protected by the Windows Filtering Platform. Available as an EXE installer and portable ZIP. [Windows instructions and limitations in Russian](Windows/README.md) |

<picture>
  <source srcset="docs/images/dashboard-dark.png" media="(prefers-color-scheme: dark)">
  <img src="docs/images/dashboard-light.png" alt="TunnelGuard dashboard showing the VPN route, packet filter status, and launch buttons">
</picture>

TunnelGuard dashboard with test data.

<details>
<summary>Simple mode screenshot</summary>

![Compact TunnelGuard window with the Claude Desktop launch button](docs/images/simple-mode.png)

</details>

## Quick start on macOS

The app currently shows its controls in Russian. Their labels are included below.

1. Download the [macOS DMG](https://github.com/Romero-Back/TunnelGuard/releases/latest) and move TunnelGuard to Applications. To protect Claude Desktop, install `Claude.app` in `/Applications` too.
2. Connect your VPN in full-tunnel TUN mode. Choose Expert mode («Интерфейс → Экспертный») and open Settings → VPN («Настройки → VPN»). Select Auto-detect («Автопоиск») or choose your VPN client manually.
3. Add your VPN's known public IPv4 address to the allowed list («Разрешённые адреса выхода»). Quit Claude Desktop and Claude Code, click Apply («Применить»), and approve the system change. Then click Check Network («Проверить сеть»).
4. For Claude Desktop, open Settings → Claude Desktop and enable Restrict Direct Launch («Ограничить прямой запуск»). Then launch Claude from TunnelGuard. For Claude Code, click Launch («Запустить») in its row to open the protected session in Terminal.

The GitHub build is ad hoc signed. If macOS asks you to approve the first launch, try opening TunnelGuard and look for Open Anyway in Privacy & Security. [Apple's instructions](https://support.apple.com/en-us/102445)

## How protection works

- **VPN detection.** Auto-detect suggests a client when both IPv4 check routes use the same recognized tunnel. TunnelGuard rechecks the route when you apply the suggestion. After reconnecting, it looks up the current interface by the saved VPN name.
- **Public IP verification.** Cloudflare and ipify must return the same allowed IPv4 address. A missing route or a different public IP blocks the launch. TunnelGuard can recognize unambiguous Network Extension tunnels and can verify the tunnel owner for Throne and Happ.
- **Claude Desktop.** The app runs in a dedicated macOS group. PF allows its IPv4 TCP and UDP traffic through the selected VPN interface and blocks IPv6. TunnelGuard checks the network again before focusing an existing protected Desktop session.
- **Claude Code.** A sandbox allows the managed process to reach a local HTTPS proxy. The proxy binds its outbound sockets to the VPN interface.

Protection covers managed processes. macOS system services, separately launched Claude Code background sessions, and split-tunnel traffic are outside that coverage. Direct TCP blocking was checked with local probes, and route loss was simulated. A physical-interface capture during a real VPN outage is still pending. [Security model in Russian](SECURITY.md) · [Test results in Russian](TESTING.md)

## Controls and diagnostics

- **Simple mode** shows the Claude Desktop launcher. **Expert mode** shows both apps, the route, the system filter, and the local event log. The shield stays in the menu bar when you close the window.
- **Check Network** verifies the filter and public IPv4. **TCP Leak Test** checks direct IPv4 and IPv6 TCP connections to local test ports from the Desktop group.
- **Emergency Stop** blocks new launches, revokes Code proxy access, and requests that the managed Desktop session stop. Use the menu or ⌥⇧⌘P while TunnelGuard is running.

### New in the source build

- **Settings → General («Настройки → Общие»).** Enable Launch at Login so the shield appears in the menu bar when you sign in. You can also enable notifications about a Desktop session stopping and protection becoming available again.
- **Diagnostics → Save Report («Диагностика → Сохранить отчёт…»).** Saves a local JSON file with version numbers, protection status, and the last check error code. It omits IP addresses, interface names, paths, and request contents.
- **Diagnostics → Repair Protection («Диагностика → Восстановить защиту…»).** Quit both Claude apps, then approve reinstalling the filter helper for the selected VPN. TunnelGuard runs the network check again afterward.

## Updates

To update TunnelGuard, select Check for Updates («Проверить обновления…») in its menu. Sparkle verifies the update signature before installing. If you have version 0.5.3 or older, start by installing the current DMG.

To update Claude Desktop, quit Claude and select Restore Normal Launch («Восстановить обычный запуск») in Settings → Claude Desktop. Update Claude, then turn Restrict Direct Launch back on.

## Command line

```sh
launcher="/Applications/TunnelGuard.app/Contents/Resources/NativeLauncher/tunnelguard-native"
"$launcher" cli status
"$launcher" cli check
"$launcher" cli fingerprint
"$launcher" cli leak-test
"$launcher" cli launch-code
"$launcher" cli launch-code --executable /absolute/path/to/claude
"$launcher" cli panic
"$launcher" cli resume
```

In the source tree, use `python3 -B Scripts/tunnelguard-native.py cli` with the same subcommands. You can pass `--expected-egress` once for every allowed IPv4 address. To launch protected Claude Desktop, use the app.

## Development

Install the Xcode Command Line Tools to build locally.

```sh
app=$(sh Packaging/macOS/build-app.sh -c release)
open "$app"
```

```sh
python3 -B Tests/check_free_launcher.py
python3 -B Tests/check_native_launcher.py
python3 -B Tests/check_desktop_gate.py
python3 -B Tests/check_control.py
```

[Architecture in Russian](ARCHITECTURE.md) · [Lab tools and Debian VM instructions in Russian](README.md#экспериментальные-режимы-и-инструменты) · [Changelog in Russian](CHANGELOG.md) · [Report an issue](https://github.com/Romero-Back/TunnelGuard/issues)

When reporting a problem, include the app and OS versions, VPN client, steps to reproduce, and error message. Remove personal addresses, private keys, subscription URLs, and configuration contents before sharing.
