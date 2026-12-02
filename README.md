# TunnelGuard на macOS

Для Windows 11 x64 доступна [версия 0.1.2 Preview с установщиком EXE и портативным ZIP](https://github.com/Romero-Back/TunnelGuard/releases/tag/windows-v0.1.2). [Инструкция для Windows](Windows/README.md).


TunnelGuard — локальный kill switch для обычного Claude Desktop на macOS. Он запускает Claude с отдельными сетевыми правилами, которые пропускают его соединения только через выбранный VPN.

## Обычный Claude Desktop на Mac

«Запустить Claude» открывает установленный `/Applications/Claude.app` с обычным профилем пользователя после проверки выбранного VPN, разрешённого IPv4 выхода и фильтра macOS PF. «Открыть Claude» заново проверяет сеть перед переключением в уже запущенный защищённый сеанс. При сбое проверки TunnelGuard показывает ошибку и остаётся на своём окне.

### Установка из GitHub Releases

1. Установи TunnelGuard и Claude Desktop на Mac с Apple Silicon. [Скачать TunnelGuard](https://github.com/Romero-Back/TunnelGuard/releases/latest).
2. Подключи VPN в полнотуннельном режиме TUN и открой «Настройки → VPN» в экспертном режиме. «Автопоиск» предлагает клиента, если оба контрольных маршрута IPv4 указывают на один распознанный туннель. Можно также выбрать клиента вручную. Добавь его разрешённый публичный IPv4. Режим «Авто» в списке IPv4 принимает любой адрес из списка.
3. Закрой Claude Desktop и Claude Code. Нажми «Применить» рядом с VPN и подтверди изменение защиты паролем администратора. Для уже настроенного V2Pro сохраняется прежний выбор. При смене VPN установленный помощник Claude обновляется вместе с правилами PF.
4. Нажми «Проверить сеть». Для Claude Desktop включи ограничение прямого запуска в «Настройки → Claude Desktop», затем нажми «Запустить Claude».

TunnelGuard показывает активные интерфейсы `utun` с однозначным именем Network Extension, а также туннели Throne и Happ, если может подтвердить их владельца по установленному приложению в `/Applications`. Сохраняется имя клиента, поэтому после переподключения TunnelGuard ищет актуальный интерфейс. Неизвестный владелец, неоднозначное сопоставление и режим HTTP/SOCKS без туннеля не дают разрешения на запуск. Проверка маршрута и двух источников IPv4 обязательна для каждого клиента.

У GitHub-сборки локальная подпись. Если macOS попросит разрешить первый запуск, вариант «Всё равно открыть» появляется в разделе «Конфиденциальность и безопасность» после попытки открыть приложение. [Инструкция Apple](https://support.apple.com/en-us/102445).

Если Claude уже открыт отдельно, закрой его перед защищённым запуском. «Проверить сеть» проверяет сетевой фильтр и текущий IPv4 выхода. «Остановить» завершает защищённый экземпляр Claude. Адреса, тема и акцентный цвет хранятся в настройках TunnelGuard на Mac.

Фильтр применяется к выделенной macOS-группе, в которой запускаются Claude и его дочерние процессы. Он разрешает исходящие IPv4 TCP и UDP только на выбранном интерфейсе VPN и блокирует IPv6. Системные службы macOS работают от своего имени. Границы защиты описаны в [SECURITY.md](SECURITY.md). [Ограничения PF в macOS](https://developer.apple.com/documentation/technotes/tn3165-packet-filter-is-not-api).

### Первый запуск из исходников

Нужны Xcode Command Line Tools. Собери и открой приложение, затем выполни те же действия в окне TunnelGuard.

```sh
app=$(sh Packaging/macOS/build-app.sh -c release)
open "$app"
```

GitHub Actions собирает DMG и публикует SHA-256 для каждого тега вида `v0.4.2`. Тег должен совпадать с версией в `Packaging/macOS/TunnelGuard-Info.plist`.

## Ранее испытанный запуск Claude Desktop в VM

Бесплатный вариант запускает официальный Claude Desktop для Linux ARM64 в выделенной Debian VM через Lima 2.3 или новее. Подготовка использует пакеты Debian и подписанный репозиторий Anthropic. Гость работает отдельно от исходной macOS-сборки Claude и использует свой профиль. [Установка Claude Desktop для Linux](https://support.claude.com/en/articles/10065433-install-claude-desktop), [Lima](https://lima-vm.io/).

### Запуск из терминала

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

## Бесплатный запуск через VPN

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

В тесте установленный Claude Code обменялся HTTPS-запросом и ответом с тестовым сервером через прокси без реальной учётной записи. Этот способ охватывает команду и её обычных потомков. Нативная macOS-сборка Claude Desktop упирается в ошибку запуска песочницы Electron, поэтому для Desktop используется отдельный гостевой режим. Поддержка фонового процесса Claude Code, split tunneling и уже запущенных приложений пока отсутствует. Подробности — в [модели безопасности](SECURITY.md) и [результатах тестов](TESTING.md).

На текущем профиле V2Pro оба сервиса сообщили IPv4 даже при проверке через IPv6-сокеты. Поэтому в строгой проверке текущий профиль подтвердился для IPv4, а доступ к IPv6-назначениям заблокирован.

При подключённом V2Pro можно симулировать потерю туннеля в самом запускаторе. Для проверки на утечки при реальном обрыве нужен захват трафика на физическом интерфейсе.

## Сборка и локальная проверка профиля

```sh
swift build
python3 Tests/check_profile.py "$(swift build --show-bin-path)/tunnelguard-check-profile"
swift run tunnelguard-check-profile /path/to/sing-box.json
```

Проверка профиля работает локально и ничего не меняет в сети. Она проверяет форму описания маршрута, отсутствие дополнительных выходов и DNS через VLESS. Для первого испытания адрес VPN-сервера и DNS-сервера задаётся IP-адресом, чтобы проверку не усложняло разрешение их имён до установки туннеля. Имя для TLS можно задать в `tls.server_name`. Некоторые рабочие профили sing-box выходят за пределы этой тестовой схемы. Фактические маршруты и корректность полного конфига нужно проверять отдельно.

## Ранее собранный эксперимент с Network Extension

`TunnelGuardFilterProbe` содержит минимальный `NEFilterDataProvider`. Его тестовая политика запрещает новые соединения от бинарника с идентификатором подписи `app.tunnelguard.lab.networkprobe`. Политика рассчитана на выделенный тестовый бинарник. Соединения с нераспознанным источником пропускаются. Защиты Claude, обработки обрыва TUN и установки расширения в этой сборке пока нет.

### Лабораторная сборка

```sh
lab_dir=$(sh Packaging/macOS/build-lab.sh)
```

Скрипт собирает `TunnelGuardLab.app` с расширением `app.tunnelguard.lab.filter.systemextension` и отдельный `tunnelguard-network-probe` в каталоге, путь к которому печатает в stdout. Приложение показывает подготовленную конфигурацию фильтрации сокетов. Сборка не обращается к системным настройкам сети. Скопированная проба получает локальную ad hoc подпись с идентификатором, который проверяет фильтр.

Проба принимает транспорт, IP-адрес или имя хоста, порт и необязательный таймаут в секундах (по умолчанию 5). TCP проверяет установление соединения, для UDP нужен эхо-сервер, который вернёт отправленную датаграмму. Используй порт своего тестового сервера.

```sh
"$lab_dir/tunnelguard-network-probe" tcp 127.0.0.1 8888
"$lab_dir/tunnelguard-network-probe" udp ::1 8889 3
```

### Подпись для активации эксперимента на macOS

Выбран путь прямой установки вне Mac App Store. Нужны сертификат `Developer ID Application` с приватным ключом и два отдельных профиля `Developer ID` с включённой возможностью Network Extensions для `app.tunnelguard.lab` и `app.tunnelguard.lab.filter`. Оба профиля должны разрешать `content-filter-provider-systemextension`. В `Packaging/macOS` подготовлены соответствующие entitlements. Право `com.apple.developer.system-extension.install` указано у приложения-контейнера. [Развёртывание Network Extension на macOS](https://developer.apple.com/documentation/technotes/tn3134-network-extension-provider-deployment), [Network Extensions Entitlement](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.developer.networking.networkextension), [System Extension Entitlement](https://developer.apple.com/documentation/bundleresources/system-extensions).

Для подписанной сборки каждый профиль помещается в `Contents/embedded.provisionprofile` своего пакета. Расширение подписывается первым, контейнер вторым, с одним Team ID, Hardened Runtime и защищёнными метками времени. Затем сборка проходит нотарификацию. Для активации macOS проверяет подпись, размещение приложения в `/Applications` и запрашивает пользовательское одобрение при необходимости. `codesign`, `notarytool` и `stapler` уже доступны через Command Line Tools на этом Mac. [Профили подписи macOS](https://developer.apple.com/documentation/technotes/tn3125-inside-code-signing-provisioning-profiles), [Подпись через командную строку](https://developer.apple.com/documentation/xcode/creating-distribution-signed-code-for-the-mac/), [Нотарификация](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution/), [Активация системных расширений](https://developer.apple.com/documentation/systemextensions/installing-system-extensions-and-drivers/).

## Обновления

В TunnelGuard 0.5.4 и новее команда «Проверить обновления…» доступна в меню приложения и под значком щита. В окне обновления выбери установку. Sparkle скачает подписанный релиз, проверит подпись, заменит приложение и перезапустит TunnelGuard. Лента и архивы обновлений публикуются в GitHub Releases.

При переходе с версии 0.5.3 или старее один раз установи TunnelGuard 0.5.4 или новее из DMG. Последующие обновления устанавливаются через приложение.

## Ограничение прямого запуска Claude Desktop

В экспертном режиме открой «Настройки» → «Claude Desktop» → «Ограничить прямой запуск». Нужны рабочий фильтр PF, разрешённый IPv4 и закрытый Claude. Настройка попросит подтверждение администратора. После активации установленная копия Claude открывается через TunnelGuard, а прямой запуск из Finder и Dock блокируется правами файловой системы. В 0.5.7 кнопка запуска в TunnelGuard доступна только после подтверждения ограничения. Если режим выключен, Finder и Dock сохраняют возможность прямого запуска.

Чтобы обновить Claude Desktop или вернуть обычный запуск, закрой Claude и выбери «Восстановить обычный запуск» в том же разделе. Оригинал восстанавливается из локальной резервной копии. Отдельные копии Claude, скачанные или установленные в другом месте, находятся вне этого ограничения. Ограничение относится к запуску нового процесса. Dock может показать окно уже запущенного Claude.

Кнопка «Настроить на другом Mac» во вкладке «Claude Desktop» показывает шаги настройки и копирует инструкцию со ссылкой на релиз. Настройка выполняется на другом Mac с его собственным разрешённым IPv4.

## Режимы окна и строка меню

В меню «Интерфейс» доступны «Простой» и «Экспертный» режимы. Простой показывает одну кнопку запуска или открытия Claude Desktop. Экспертный открывает панель приложений, диагностику и настройки. Выбранный режим сохраняется локально.

Значок щита в строке меню macOS остаётся доступен после закрытия окна. Через него можно открыть TunnelGuard, запустить Claude Desktop, сменить режим, проверить сеть и выполнить аварийную остановку.

## Панель наблюдения и CLI

На главной отображаются наблюдаемый маршрут, состояние службы PF, управляемые сеансы и последние события. В разделе «Маршруты» можно выбрать каждый узел схемы. «Диагностика» проверяет совместимость выбранного подключения VPN и показывает его отпечаток. Тест утечек проверяет прямой TCP по IPv4 и IPv6 к контрольным локальным портам.

Claude Code запускается в Terminal после сетевой проверки. Для нестандартной установки укажи исполняемый файл в CLI. Панель отслеживает защищённые сеансы, созданные этим запускатором. Аварийная остановка доступна в меню и по сочетанию ⌥⇧⌘P. Чтобы затем запустить Code заново, заверши старый сеанс в Terminal и разреши новые запуски.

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

Из исходников используется `python3 -B Scripts/tunnelguard-native.py cli` с теми же подкомандами. Для проверок и запуска можно передать `--expected-egress` несколько раз. По умолчанию берутся разрешённые IPv4 из настроек приложения. Защищённый запуск Desktop доступен в окне. Возможности наблюдения и границы тестов описаны в [SECURITY.md](SECURITY.md).
