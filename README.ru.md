# Korugu Kontrol Editor

[English version](README.md)

Кроссплатформенный конфигуратор для **KORG nanoPAD 1** (оригинальный, USB `VID_0944/PID_010E`, внутренний код `X07840`) —
бесплатная замена KORG Kontrol Editor, а также CLI и библиотека протокола на чистом Python.

Вайбкод: GigaChat Reason

![Вкладка «Сцены»](screenshot.png)

## Структура

| Путь | Что внутри |
|---|---|
| `korugu/` | Ядро на чистом Python (без Qt): SysEx-протокол, контейнеры KORG Editor, транспорты (нативный ALSA для Linux, WinMM, mido как fallback), сессия устройства, операции, CLI |
| `korugu_gui/` | Панель Qt Widgets (PySide6): `app.py`, переводы EN/RU в `i18n.py` |
| `tests/` | `unittest`: кодек, контейнеры (байт-в-байт), сессия на эмулированном устройстве, разбор ALSA/декодер — 36 тестов |
| `docs/` | `protocol.md` (проверенный протокол nanoPAD), `devices.md`, `research.md` (файлы редактора, ссылки) |
| `reference/` | Официальный Korg `nanoPAD MIDI Implementation` (Rev 1.00, 2008.12.04) |
| `captures/` | Живой SysEx-зонд (`probe-01.jsonl`) и бэкап устройства (`device-backup.json`) |
| `packaging/` | Спецификации PyInstaller, скрипт сборки AppImage, `.desktop` и иконка; CI в `.github/workflows/build.yml` |
| `AGENTS.md` | Краткий контекст для ИИ-агентов / новых разработчиков: что известно, что проверено и как продолжать |

## Запуск

```bash
# GUI (Windows: WinMM через ctypes; Linux: нативный ALSA через ctypes;
# macOS или опциональный fallback в Linux: mido + python-rtmidi)
python -m pip install PySide6-Essentials
python -m pip install mido python-rtmidi        # macOS или опциональный fallback в Linux
python -m korugu_gui                            # язык интерфейса: по умолчанию English
python -m korugu_gui --lang ru                  # запуск на русском
python -m korugu_gui --connect                  # подключиться и прочитать устройство при старте

# CLI
python -m korugu list
python -m korugu info
python -m korugu dump-scene --json scene.json --syx scene.syx
python -m korugu dump-global --json global.json
python -m korugu backup -o backup.json          # глобальные настройки + все 4 сцены
python -m korugu write-scene backup.json --scene-index 2 --slot 2 --yes --verify
python -m korugu restore backup.json --yes      # глобальные настройки + сцены 0..3
python -m korugu diff a.json b.json
python -m korugu monitor

# Тесты
python -m unittest discover -s tests -v
```

`pip install -e .` устанавливает консольные скрипты `korugu` и `korugu-editor`. Ядру не нужны сторонние зависимости.

## Транспорты (backend)

`--backend` (в CLI) выбирает транспорт; `auto` использует следующий порядок:

| Платформа | Порядок `auto` | Примечания |
|---|---|---|
| Windows | `winmm` → `mido` | WinMM через ctypes, pip-пакеты не нужны |
| Linux | `aseq` → `rawmidi` → `mido` | `aseq`: ALSA sequencer через `libasound` (ctypes); `rawmidi`: fallback через `/dev/snd/midiC*D*`; `mido` — последний fallback |
| macOS | `mido` | требует `mido` + `python-rtmidi` |

Явные значения: `auto`, `alsa` (`aseq` → `rawmidi`), `aseq`, `rawmidi`, `winmm`, `mido`.
Нативным Linux-транспортам не нужны сторонние Python-пакеты, и они работают вместе с PipeWire.

## Скрипты запуска

| Скрипт | Платформа | Назначение |
|---|---|---|
| `run-windows.bat` | Windows | GUI с окном консоли; подключается при запуске |
| `run-windows-silent.vbs` | Windows | GUI без окна консоли (для ярлыка на рабочем столе) |
| `run-linux.sh` | Linux | GUI; проверяет Python и PySide6, подключается при запуске |
| `korugu-cli.bat` | Windows | Обёртка CLI, например `korugu-cli.bat info` |
| `korugu-cli.sh` | Linux | Обёртка CLI, например `./korugu-cli.sh info` |

Все лаунчеры сами переходят в папку проекта и передают дополнительные аргументы (`--lang ru`, `--tab 3`, ...).
В Linux один раз после копирования выполните `chmod +x run-linux.sh korugu-cli.sh`.

## Язык интерфейса

По умолчанию GUI на английском. **View → Language → Русский** переключает весь интерфейс на русский на лету
(без перезапуска; подключение, изменённые данные и выбранная сцена сохраняются). Русские строки лежат только в
`korugu_gui/i18n.py`; английские ключи — исходные строки.

## Что умеет

Повторяет KORG Kontrol Editor: 4 сцены (имя, X-Y Pad и Pad-Touch, 12 Trigger Pads с 8 номерами Note/CC,
Momentary/Toggle, CC off/on, Roll/Flam), Global (MIDI-канал, Velocity Curve, Const Velocity),
чтение/запись сцены / набора сцен / глобальных настроек, открытие/сохранение `.nanopad_set` и `.nanopad_glob`,
экспорт `.syx`. Дополнительно: JSON-бэкап/восстановление, транспонирование сцены, хроматическая раскладка падов,
копирование/сброс сцены, MIDI-монитор, команды CLI `diff`/`inspect`, скриптуемое API библиотеки.

## Платформы и статус

- **Windows 10** (Python 3.15, PySide6 6.12.1): проверено на живом nanoPAD — см. `STATUS.md`.
- **Linux** (Python 3.14, PySide6 6.12.1): проверено на живом nanoPAD с нативным ALSA backend (`aseq` основной,
  `rawmidi` fallback, `mido` опциональный fallback): чтение, бэкап, запись/проверка/восстановление и GUI.
  Драйвер Korg не нужен — устройство class-compliant USB-MIDI.
- **macOS**: backend `mido` + `python-rtmidi` реализован, но ещё не проверен.

## Упаковка и дистрибуция

GitHub Actions (`.github/workflows/build.yml`) собирает и тестирует артефакты для всех трёх платформ без устройства:

| Job | Runner | Артефакт |
|---|---|---|
| `linux` | `ubuntu-22.04` | тесты, `Korugu-Kontrol-Editor-<version>-linux-x86_64.tar.gz`, обновляемый `...-x86_64.AppImage` + `.zsync` |
| `windows` | `windows-latest` | `Korugu-Kontrol-Editor-<version>-windows-x86_64.zip` |
| `macos` | `macos-15` | `Korugu-Kontrol-Editor-<version>-macos-<arch>.dmg` |
| `release` | `ubuntu-22.04`, по тегам `v*` | GitHub Release со всеми артефактами |

Спецификации PyInstaller лежат в `packaging/`: `korugu-editor.spec` (GUI-бандл onedir, macOS `.app`) и `korugu-cli.spec` (однофайловый CLI). Локальная сборка:

```bash
python -m pip install PySide6-Essentials mido python-rtmidi pyinstaller
python -m PyInstaller --noconfirm --clean packaging/korugu-editor.spec
python -m PyInstaller --noconfirm --clean packaging/korugu-cli.spec
./packaging/appimage/build-appimage.sh   # Linux; нужен zsyncmake; appimagetool скачивается или задаётся APPIMAGETOOL
```

AppImage содержит update information `gh-releases-zsync|<owner>|<repo>|latest|Korugu-Kontrol-Editor-*.AppImage.zsync` (по умолчанию `Omega9/Korugu-Kontrol-Editor`; переопределяется `GITHUB_REPO_OWNER`, `GITHUB_REPO_NAME` или `APPIMAGE_UPDATE_INFO`). Для обновлений публикуйте в GitHub Release и AppImage, и `.AppImage.zsync`. Подробности и требования — в `packaging/README.md`.

## Ограничения и дальнейшие шаги

- Реализован и проверен только оригинальный nanoPAD (`X07840`). Как добавить nanoPAD2, nanoKONTROL2, nanoKEY2 — см. `docs/devices.md`.
- `restore` / «Write all to device» не выполнялись на реальном устройстве (чтобы не перезаписать все сцены);
  запись одной сцены проверена на Linux с изменёнными данными и последующим восстановлением (на Windows — с теми же данными).
- Готовые сборки для Windows/macOS собираются в CI, но ещё не проверены на реальном nanoPAD.
- Байтовые области, помеченные как «dummy» (global 3..63, хвост сцены), сохраняются как прочитаны и не интерпретируются.

## Заметки по UI

- Вкладка Scenes показывает векторную схему nanoPAD (корпус, X-Y pad с текущим назначением CC/PB, 12 падов с нотами);
  клик по паду выбирает его. Отрисовка реализована в `NanoPadLineArt` в `korugu_gui/app.py`.
- Вкладка Monitor начинает слушать автоматически при открытии, если есть подключение (и при подключении на этой вкладке);
  строка статуса поясняет, активно ли прослушивание. Входящие Note On/Off, CC, Pitch Bend и SysEx показываются как hex.
