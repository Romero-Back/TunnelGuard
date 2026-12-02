# TunnelGuard

TunnelGuard — бесплатная программа для тех, кто пользуется Claude через VPN и хочет защитить его от случайного выхода в интернет через обычное подключение. На Mac она проверяет VPN и адрес выхода перед запуском Claude Desktop или Claude Code. Если проверка не проходит, TunnelGuard блокирует запуск. Для Windows доступна экспериментальная версия.

**In English.** TunnelGuard is a free app for people who use Claude over a VPN and want to prevent accidental connections over their regular network. On macOS, it checks the VPN and its public IP before starting Claude Desktop or Claude Code. If a check fails, TunnelGuard blocks the launch. An experimental Windows build is available. [Read in English](README.en.md)

[Скачать для macOS](https://github.com/Romero-Back/TunnelGuard/releases/latest) · [Скачать Windows Preview](https://github.com/Romero-Back/TunnelGuard/releases/tag/windows-v0.1.2) · [История изменений](CHANGELOG.md)

| Платформа | Что можно запустить |
| --- | --- |
| **macOS 13+ · Apple Silicon** | Установленный Claude Desktop с обычным профилем и Claude Code в Terminal. Для настройки защиты Desktop нужны права администратора. |
| **Windows 11 x64 · Preview** | Выбранный `Claude.exe` под защитой Windows Filtering Platform. Доступны установщик EXE и портативный ZIP. [Инструкция и ограничения Windows Preview](Windows/README.md) |

[Быстрый старт](#быстрый-старт-на-macos) · [Как устроена защита](#как-устроена-защита) · [Управление](#управление-и-диагностика) · [Разработка](#разработка)

<picture>
  <source srcset="docs/images/dashboard-dark.png" media="(prefers-color-scheme: dark)">
  <img src="docs/images/dashboard-light.png" alt="Панель TunnelGuard с маршрутом VPN, состоянием фильтра и кнопками запуска Claude">
</picture>

Панель TunnelGuard с тестовыми данными.

<details>
<summary>Скриншот простого режима</summary>

![Компактное окно TunnelGuard с кнопкой запуска Claude Desktop](docs/images/simple-mode.png)

</details>

## Быстрый старт на macOS

1. **Установи TunnelGuard.** Скачай DMG из [GitHub Releases](https://github.com/Romero-Back/TunnelGuard/releases/latest) и перенеси TunnelGuard в «Программы». Для защищённого запуска Claude Desktop приложение `Claude.app` тоже должно находиться в `/Applications`.
2. **Подключи VPN.** Включи полнотуннельный режим TUN. В TunnelGuard выбери «Интерфейс → Экспертный», затем открой «Настройки → VPN». Используй «Автопоиск» или выбери клиент вручную.
3. **Подтверди выход.** Добавь известный публичный IPv4 своего VPN в «Разрешённые адреса выхода». Закрой Claude Desktop и Claude Code, нажми «Применить» рядом с выбором VPN и подтверди действие паролем администратора. Затем нажми «Проверить сеть».
4. **Запусти Claude через TunnelGuard.** Для Desktop в «Настройки → Claude Desktop» включи «Ограничить прямой запуск», затем запусти Claude. Для установленного Claude Code нажми «Запустить» в строке Claude Code. Сеанс откроется в Terminal.

У GitHub-сборки локальная подпись. Если macOS при первом запуске запросит подтверждение, после попытки открыть приложение выбери «Всё равно открыть» в разделе «Конфиденциальность и безопасность». [Инструкция Apple](https://support.apple.com/en-us/102445)

## Как устроена защита

1. **Выбор туннеля.** В 0.5.10 «Автопоиск» предлагает VPN-клиент, когда оба контрольных маршрута IPv4 ведут через один распознанный TUN-туннель. Перед применением маршрут проверяется повторно. TunnelGuard сохраняет имя клиента и после переподключения ищет его текущий интерфейс `utun`.
2. **Проверка IP выхода.** Cloudflare и ipify должны подтвердить один и тот же разрешённый публичный IPv4. Режим «Авто · любой из списка» принимает любой IPv4, который ты добавил в список. Для существующей настройки V2Pro сохраняется прежний выбор. При смене клиента обновляются правила PF и системный помощник Claude.
3. **Защищённый запуск.** Claude Desktop запускается с выделенной группой macOS. PF разрешает ей TCP и UDP по IPv4 через выбранный VPN и блокирует IPv6. TunnelGuard также повторяет проверку перед переключением в окно управляемого Desktop. Claude Code запускается в песочнице с доступом к локальному HTTPS-прокси, который привязывает свои внешние сокеты к VPN-интерфейсу.

**Совместимость VPN.** TunnelGuard распознаёт активные туннели с однозначным системным именем Network Extension и туннели Throne и Happ, если может подтвердить владельца по приложению в `/Applications`. Для защищённого запуска нужен определённый владелец туннеля и полнотуннельный маршрут. При неизвестном маршруте или несовпадении IPv4 запуск блокируется.

**Границы.** Защита действует на управляемые процессы. Системные службы macOS, отдельно запущенные фоновые сеансы Claude Code и трафик при split tunneling остаются за её пределами. Блокировку прямого TCP проверяли локальными пробами, а потерю маршрута — в симуляции. Для проверки реального обрыва VPN ещё нужен отдельный стенд с захватом трафика. [Модель безопасности](SECURITY.md) · [Результаты испытаний](TESTING.md) · [Документация Apple по PF](https://developer.apple.com/documentation/technotes/tn3165-packet-filter-is-not-api)

## Управление и диагностика

- **Простой режим** показывает кнопку запуска Claude Desktop. **Экспертный режим** открывает панель приложений, схему маршрута, состояние PF, локальный журнал и настройки. Значок щита остаётся в строке меню после закрытия окна.
- **«Проверить сеть»** проверяет фильтр и IPv4 выхода. **«Проверить утечки TCP»** проверяет блокировку прямых соединений к локальным портам IPv4 и IPv6 из группы Desktop.
- **«Аварийная остановка»** блокирует новые запуски, отзывает доступ прокси Code и отправляет команду остановки управляемому Desktop. Команда доступна в меню и по ⌥⇧⌘P, пока запущен TunnelGuard. Для нового сеанса Code закрой старый в Terminal и разреши новые запуски.

### Новые функции в версии из исходников

- **«Настройки → Общие».** Включи запуск TunnelGuard при входе в macOS, чтобы значок щита сразу появился в строке меню. Здесь же можно разрешить уведомления об остановке Claude Desktop при потере защиты и о её восстановлении. Нажатие на уведомление открывает TunnelGuard.
- **«Диагностика → Сохранить отчёт…».** Сохраняет локальный JSON с версией приложения и macOS, статусами защиты и кодом последней ошибки сетевой проверки. В отчёт входят только диагностические поля, без IP, имён интерфейсов, путей и запросов.
- **«Диагностика → Восстановить защиту…».** Закрой Claude Desktop и Claude Code. Подтверди переустановку помощника для текущего VPN паролем администратора. TunnelGuard повторит сетевую проверку после установки.

### Обновления

- **TunnelGuard.** В меню приложения или под значком щита выбери «Проверить обновления…». Sparkle проверит подпись обновления, заменит приложение и перезапустит его. При переходе с версии 0.5.3 или старее сначала установи актуальный DMG.
- **Claude Desktop.** Закрой Claude, затем в «Настройки → Claude Desktop» выбери «Восстановить обычный запуск». TunnelGuard восстановит оригинал из локальной резервной копии. Обнови Claude и повторно включи «Ограничить прямой запуск». Прямой запуск из Finder и Dock в защищённом режиме блокируется для управляемой копии. Уже запущенное окно можно вывести на передний план из Dock.

Кнопка «Настроить на другом Mac» копирует инструкцию и ссылку на релиз. На другом Mac нужно указать разрешённый IPv4 его VPN.

### CLI на macOS

В установленной сборке доступны те же проверки и управление Claude Code из Terminal.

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

Из исходников используй `python3 -B Scripts/tunnelguard-native.py cli` с теми же подкомандами. Проверки и запуск Code используют разрешённые IPv4 из настроек. Список можно задать явно, передав `--expected-egress` для каждого адреса. Защищённый запуск Desktop доступен в окне TunnelGuard.

## Разработка

Для локальной сборки нужны Xcode Command Line Tools. После сборки и запуска из исходников настрой защиту через окно приложения.

```sh
app=$(sh Packaging/macOS/build-app.sh -c release)
open "$app"
```

Автотесты запускатора, сетевых проверок и ограничения прямого запуска можно прогнать отдельно.

```sh
python3 -B Tests/check_free_launcher.py
python3 -B Tests/check_native_launcher.py
python3 -B Tests/check_desktop_gate.py
python3 -B Tests/check_control.py
```

GitHub Actions собирает DMG, SHA‑256 и подписанную ленту Sparkle. Тег релиза должен совпадать с версией в `Packaging/macOS/TunnelGuard-Info.plist`.

[Архитектура](ARCHITECTURE.md) · [Ход разработки](PROGRESS.md) · [Планы](ROADMAP.md) · [Сообщить о проблеме](https://github.com/Romero-Back/TunnelGuard/issues)

При сообщении о проблеме укажи версии TunnelGuard и ОС, название VPN-клиента, шаги воспроизведения и текст ошибки без личных адресов, ключей, ссылок подписки и содержимого конфигов.

## Экспериментальные режимы и инструменты

### Claude Desktop в Debian VM

Бесплатный вариант запускает официальный Claude Desktop для Linux ARM64 в выделенной Debian VM через Lima 2.3 или новее. Подготовка использует пакеты Debian и подписанный репозиторий Anthropic. Гость работает отдельно от исходной macOS-сборки Claude и использует свой профиль. [Установка Claude Desktop для Linux](https://support.claude.com/en/articles/10065433-install-claude-desktop), [Lima](https://lima-vm.io/).

#### Запуск из терминала

Для подготовки VM из терминала выполни один раз:

```sh
python3 -B Scripts/tunnelguard-desktop.py --prepare
```

Для проверки и запуска укажи ожидаемый публичный IP полнотуннельного VPN вместо `PUBLIC_VPN_IP`.

```sh
python3 -B Scripts/tunnelguard-desktop.py --probe --expected-egress PUBLIC_VPN_IP
python3 -B Scripts/tunnelguard-desktop.py --expected-egress PUBLIC_VPN_IP
```

Запуск выводит локальный адрес `vnc://127.0.0.1:…` и временный пароль для «Общего экрана» macOS. Оставь команду работающей во время использования Claude. Firefox для входа запускается внутри гостя и использует тот же прокси. Для завершения закрой Claude или прерви команду через `Ctrl+C`. При потере прокси ядро гостя сохраняет блокировку прямой сети.

Локальный диск и ключ Lima хранятся в `.build/desktop-lima`. На Apple Silicon VM настроена на 3 ГиБ RAM и разреженный диск до 14 ГиБ. Удаление каталога VM уничтожит её собственный профиль Claude. Запуск и сетевые ограничения проверены без реальной учётной записи. Cowork с вложенной виртуализацией и возможности, которых нет в Linux-версии, остаются вне текущего режима.

### Отдельный запускатор Claude Code

Запускатор использует Python 3 и встроенный в macOS `sandbox-exec`. Он работает от обычного пользователя. Подключи выбранный VPN и начни с тестового запроса.

```sh
python3 Scripts/tunnelguard-run.py --check-v2pro
python3 -B Tests/check_free_launcher.py
```

Для запущенной команды и её дочерних процессов песочница разрешает исходящий TCP только на локальный порт прокси. Прокси принимает HTTPS CONNECT на порт 443, проверяет маршрут до каждого адреса и привязывает сокет к найденному интерфейсу VPN. При пропаже маршрута он отклоняет новые соединения и закрывает активные. Домены разрешаются через Cloudflare DNS over HTTPS по тому же туннелю. Cloudflare получает имена, запрошенные прокси. Прямой TCP, UDP и доступ к сокету системного DNS проверены отдельно. [Cloudflare DNS over HTTPS](https://developers.cloudflare.com/1.1.1.1/encryption/dns-over-https/).

Для запуска Claude Code укажи ожидаемый внешний IP из настроек своего полнотуннельного VPN-профиля или от его администратора. Подставь его вместо текста `PUBLIC_VPN_IP`. Флаг можно повторить для нескольких известных адресов, включая IPv6. Перед подключением приложений Cloudflare и ipify должны сообщить один и тот же разрешённый адрес для соответствующего семейства. Без подтверждения прокси отклоняет запрос. [Поддержка прокси в Claude Code](https://code.claude.com/docs/en/network-config#proxy-configuration), [ipify](https://www.ipify.org/), [Cloudflare trace](https://developers.cloudflare.com/fundamentals/reference/cdn-cgi-endpoint/).

```sh
python3 Scripts/tunnelguard-run.py --expected-egress PUBLIC_VPN_IP -- claude
```

В тесте установленный Claude Code обменялся HTTPS-запросом и ответом с тестовым сервером через прокси без реальной учётной записи. Этот способ охватывает команду и её обычных потомков. Для установленного Claude Desktop используется отдельная защита PF. [Модель безопасности](SECURITY.md) · [Результаты испытаний](TESTING.md)

На текущем профиле V2Pro оба сервиса сообщили IPv4 даже при проверке через IPv6-сокеты. Поэтому в строгой проверке текущий профиль подтвердился для IPv4, а доступ к IPv6-назначениям заблокирован.

При подключённом V2Pro можно симулировать потерю туннеля в самом запускаторе. Для проверки на утечки при реальном обрыве нужен захват трафика на физическом интерфейсе.

### Локальная проверка профиля sing-box

```sh
swift build
python3 Tests/check_profile.py "$(swift build --show-bin-path)/tunnelguard-check-profile"
swift run tunnelguard-check-profile /path/to/sing-box.json
```

Проверка профиля работает локально и ничего не меняет в сети. Она проверяет форму описания маршрута, отсутствие дополнительных выходов и DNS через VLESS. Для первого испытания адрес VPN-сервера и DNS-сервера задаётся IP-адресом, чтобы проверку не усложняло разрешение их имён до установки туннеля. Имя для TLS можно задать в `tls.server_name`. Некоторые рабочие профили sing-box выходят за пределы этой тестовой схемы. Фактические маршруты и корректность полного конфига нужно проверять отдельно.

### Лабораторный фильтр Network Extension

`TunnelGuardFilterProbe` содержит минимальный `NEFilterDataProvider`. Его тестовая политика запрещает новые соединения от бинарника с идентификатором подписи `app.tunnelguard.lab.networkprobe`. Политика рассчитана на выделенный тестовый бинарник. Соединения с нераспознанным источником пропускаются. Защиты Claude, обработки обрыва TUN и установки расширения в этой сборке пока нет.

#### Лабораторная сборка

```sh
lab_dir=$(sh Packaging/macOS/build-lab.sh)
```

Скрипт собирает `TunnelGuardLab.app` с расширением `app.tunnelguard.lab.filter.systemextension` и отдельный `tunnelguard-network-probe` в каталоге, путь к которому печатает в stdout. Приложение показывает подготовленную конфигурацию фильтрации сокетов. Сборка не обращается к системным настройкам сети. Скопированная проба получает локальную ad hoc подпись с идентификатором, который проверяет фильтр.

Проба принимает транспорт, IP-адрес или имя хоста, порт и необязательный таймаут в секундах (по умолчанию 5). TCP проверяет установление соединения, для UDP нужен эхо-сервер, который вернёт отправленную датаграмму. Используй порт своего тестового сервера.

```sh
"$lab_dir/tunnelguard-network-probe" tcp 127.0.0.1 8888
"$lab_dir/tunnelguard-network-probe" udp ::1 8889 3
```

#### Подпись для активации эксперимента на macOS

Выбран путь прямой установки вне Mac App Store. Нужны сертификат `Developer ID Application` с приватным ключом и два отдельных профиля `Developer ID` с включённой возможностью Network Extensions для `app.tunnelguard.lab` и `app.tunnelguard.lab.filter`. Оба профиля должны разрешать `content-filter-provider-systemextension`. В `Packaging/macOS` подготовлены соответствующие entitlements. Право `com.apple.developer.system-extension.install` указано у приложения-контейнера. [Развёртывание Network Extension на macOS](https://developer.apple.com/documentation/technotes/tn3134-network-extension-provider-deployment), [Network Extensions Entitlement](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.developer.networking.networkextension), [System Extension Entitlement](https://developer.apple.com/documentation/bundleresources/system-extensions).

Для подписанной сборки каждый профиль помещается в `Contents/embedded.provisionprofile` своего пакета. Расширение подписывается первым, контейнер вторым, с одним Team ID, Hardened Runtime и защищёнными метками времени. Затем сборка проходит нотарификацию. Для активации macOS проверяет подпись, размещение приложения в `/Applications` и запрашивает пользовательское одобрение при необходимости. [Профили подписи macOS](https://developer.apple.com/documentation/technotes/tn3125-inside-code-signing-provisioning-profiles) · [Подпись через командную строку](https://developer.apple.com/documentation/xcode/creating-distribution-signed-code-for-the-mac/) · [Нотарификация](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution/) · [Активация системных расширений](https://developer.apple.com/documentation/systemextensions/installing-system-extensions-and-drivers/)
