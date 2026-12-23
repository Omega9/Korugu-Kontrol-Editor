"""Internationalization for Korugu Kontrol Editor.

English is the default and source language: message keys are English strings.
Russian translations live only in this module. Use ``set_language()``/``tr()``.
"""
from __future__ import annotations

LANGUAGES = ("en", "ru")
_current = "en"

RU: dict[str, str] = {
    # --- application / menus / connection bar ---
    "File": "Файл",
    "Device": "Устройство",
    "View": "Вид",
    "Language": "Язык",
    "English": "English",
    "Russian": "Русский",
    "Help": "Справка",
    "About": "О программе",
    "New scene set (defaults)": "Новый набор сцен (по умолчанию)",
    "Open backup JSON…": "Открыть резервную копию JSON…",
    "Save backup JSON…": "Сохранить резервную копию JSON…",
    "Open .nanopad_set…": "Открыть .nanopad_set…",
    "Save .nanopad_set…": "Сохранить .nanopad_set…",
    "Open .nanopad_glob…": "Открыть .nanopad_glob…",
    "Save .nanopad_glob…": "Сохранить .nanopad_glob…",
    "Save .syx scene dump…": "Сохранить .syx дамп сцены…",
    "Save .syx global dump…": "Сохранить .syx дамп global…",
    "Exit": "Выход",
    "Refresh ports": "Обновить порты",
    "Read all from device (scenes + global)": "Прочитать всё с устройства (сцены + global)",
    "Write all to device (scenes + global)": "Записать всё в устройство (сцены + global)",
    "Refresh": "Обновить",
    "Connect": "Подключиться",
    "Disconnect": "Отключиться",
    "MIDI IN:": "MIDI IN:",
    "MIDI OUT:": "MIDI OUT:",
    "Not connected": "Не подключено",
    "Connected: KORG nanoPAD, channel %d": "Подключено: KORG nanoPAD, канал %d",
    "Korugu Kontrol Editor %s — X07840 protocol": "Korugu Kontrol Editor %s — протокол X07840",
    # --- tabs ---
    "Scenes": "Сцены",
    "Global": "Global",
    "Tools": "Инструменты",
    "Monitor": "Монитор",
    # --- scenes tab ---
    "Scene %d": "Сцена %d",
    "Scene name:": "Имя сцены:",
    "X-Y Pad and Pad-Touch (scene common parameters)": "X-Y Pad и Pad-Touch (общие параметры сцены)",
    "MIDI channel:": "MIDI-канал:",
    "Pad-Touch:": "Pad-Touch:",
    "X axis:": "Ось X:",
    "Pad-Touch CC#:": "Pad-Touch CC#:",
    "X CC#:": "X CC#:",
    "Pad-Touch off:": "Pad-Touch off:",
    "X polarity:": "X полярность:",
    "Pad-Touch on:": "Pad-Touch on:",
    "Y axis:": "Ось Y:",
    "Pad-Touch attack:": "Pad-Touch attack:",
    "Y CC#:": "Y CC#:",
    "Pad-Touch release:": "Pad-Touch release:",
    "Y polarity:": "Y полярность:",
    "No Assign": "Не назначено",
    "CC": "CC",
    "Pitch Bend": "Pitch Bend",
    "Normal": "Normal",
    "Reverse": "Reverse",
    "Momentary": "Momentary",
    "Toggle": "Toggle",
    "Note": "Note",
    "Trigger Pad": "Trigger Pad",
    "Assign type:": "Назначение:",
    "Switch type:": "Тип переключателя:",
    "Roll/Flam enable": "Roll/Flam enable",
    "CC off value:": "CC off value:",
    "CC on value:": "CC on value:",
    "Note# / CC# 1..8 (128 = No Assign):": "Note# / CC# 1..8 (128 = не назначено):",
    "#%d:": "№%d:",
    "Note#1: %s (%d)": "Note#1: %s (%d)",
    "Assign type: %s": "Назначение: %s",
    "Pad %-2d  %s": "Пэд %-2d  %s",
    "CC %d": "CC %d",
    "CC —": "CC —",
    "Read scene from device": "Прочитать сцену из устройства",
    "Write scene to device": "Записать сцену в устройство",
    "Read all scenes (Scene Set)": "Прочитать все сцены (Scene Set)",
    # --- global tab ---
    "Global settings (Global Data)": "Глобальные настройки устройства (Global Data)",
    "Global MIDI Channel (1..16):": "Global MIDI Channel (1..16):",
    "Velocity Curve:": "Velocity Curve:",
    "Const Velocity Value (1..127):": "Const Velocity Value (1..127):",
    "Curve 1": "Curve 1",
    "Curve 2": "Curve 2",
    "Curve 3": "Curve 3",
    "Const": "Const",
    "The device returns non-zero bytes in the global dummy area (3..63); they are preserved as read.":
        "Служебные байты global (3..63) устройство возвращает ненулевыми — они сохраняются без изменений.",
    "Read global from device": "Прочитать global из устройства",
    "Write global to device": "Записать global в устройство",
    # --- tools tab ---
    "Device backup": "Резервная копия устройства",
    "Read all from device": "Прочитать всё с устройства",
    "Write all to device": "Записать всё в устройство",
    "KORG Kontrol Editor files and SysEx dumps": "Файлы KORG Kontrol Editor и дампы SysEx",
    "Current scene operations": "Операции с текущей сценой",
    "Transpose all pad notes:": "Транспонировать все ноты пэдов:",
    "Transpose": "Транспонировать",
    "Chromatic layout of the 12 pads starting at note:": "Хроматическая раскладка 12 пэдов с ноты:",
    "Generate": "Сгенерировать",
    "Copy into current scene from:": "Скопировать в текущую сцену из:",
    "Copy scene": "Копировать сцену",
    "Reset current scene to default": "Сбросить текущую сцену по умолчанию",
    "Operation log:": "Журнал операций:",
    " semitones": " п/т",
    # --- monitor tab ---
    "Start monitoring": "Начать прослушивание",
    "Stop monitoring": "Остановить прослушивание",
    "Clear": "Очистить",
    "Shows incoming MIDI messages from the nanoPAD (notes, CC, SysEx).":
        "Показывает входящие MIDI-сообщения от nanoPAD (ноты, CC, SysEx).",
    "Note Off": "Note Off",
    "Note On": "Note On",
    "Control Change": "Control Change",
    "Pitch Bend": "Pitch Bend",
    "raw": "raw",
    "Click a pad to select it": "Выберите пэд кликом",
    "Not connected — connect to the nanoPAD to start monitoring.":
        "Нет подключения — подключитесь к nanoPAD, чтобы начать прослушивание.",
    "Listening… play pads or move the X-Y pad.": "Слушаю… нажимайте пэды или двигайте X-Y.",
    "Monitoring is off — click “Start monitoring”.": "Прослушивание выключено — нажмите «Начать прослушивание».",
    # --- status bar / log ---
    "Ready. Connect the nanoPAD and click «Connect» (or open a file/backup).":
        "Готово. Подключите nanoPAD и нажмите «Подключиться» (или откройте файл/резервную копию).",
    "Ports list: %s": "Список портов: %s",
    "Connected: IN=%r OUT=%r, global channel %d, version %s":
        "Подключено: IN=%r OUT=%r, глобальный канал %d, версия %s",
    "Disconnected.": "Отключено.",
    "Language: %s": "Язык: %s",
    "Data read from nanoPAD": "Данные прочитаны с nanoPAD",
    "Read from device: global + 4 scenes (%s)": "Прочитано с устройства: global + 4 сцены (%s)",
    "Scene %d read from device: %r": "Сцена %d прочитана из устройства: %r",
    "Scene %d read": "Сцена %d прочитана",
    "Scene %d written to device%s": "Сцена %d записана в устройство%s",
    " (read-back verification: matches)": " (проверка чтением: совпадает)",
    " (WARNING: read-back mismatch)": " (ВНИМАНИЕ: чтение не совпало)",
    " (please check)": " (проверьте)",
    "Scene %d written%s": "Сцена %d записана%s",
    "Write to device": "Запись в устройство",
    "Written to device: global and scenes 0..3.": "Записано в устройство: global и сцены 0..3.",
    "All settings written to nanoPAD": "Все настройки записаны в nanoPAD",
    "Read global: channel %d, curve %d, const %d": "Global прочитан: канал %d, curve %d, const %d",
    "Global read": "Global прочитан",
    "Global written to device.": "Global записан в устройство.",
    "Global written": "Global записан",
    "New default scene set loaded (in the editor).": "Загружен новый набор сцен по умолчанию (в редакторе).",
    "Backup opened: %s": "Открыта резервная копия: %s",
    "Backup saved: %s": "Резервная копия сохранена: %s",
    "Scene set opened: %s": "Открыт набор сцен: %s",
    "Saved: %s": "Сохранено: %s",
    "Global opened: %s": "Открыт global: %s",
    "Saved .syx scene dump (%d bytes): %s": "Сохранён .syx дамп сцены (%d байт): %s",
    "Saved .syx global dump (%d bytes): %s": "Сохранён .syx дамп global (%d байт): %s",
    "Transpose: 0 semitones — nothing changed": "Транспонирование: 0 полутонов — ничего не изменено",
    "Scene %d transposed by %+d semitones (notes changed: %d)": "Сцена %d транспонирована на %+d полутонов (изменено нот: %d)",
    "Transposed by %+d semitones (changed %d notes)": "Транспонировано на %+d п/т (изменено %d нот)",
    "Scene %d: chromatic layout from %s (%d), pads changed: %d": "Сцена %d: хроматическая раскладка с ноты %s (%d), изменено пэдов: %d",
    "Chromatic layout applied": "Хроматическая раскладка применена",
    "Source and destination are the same": "Источник и приёмник совпадают",
    "Scene %d replaced with a copy of scene %d": "Сцена %d заменена копией сцены %d",
    "Scene %d reset to default.": "Сцена %d сброшена к эталонной.",
    "Editing scene %d: %r": "Редактируется сцена %d: %r",
    # --- dialogs ---
    "No connection": "Нет подключения",
    "Connect to the nanoPAD first.": "Сначала подключитесь к nanoPAD.",
    "Select the nanoPAD MIDI IN and MIDI OUT ports.": "Выберите MIDI IN и MIDI OUT порты nanoPAD.",
    "Connection": "Подключение",
    "Read all": "Прочитать всё",
    "Read global and all 4 scenes from the device?\nThe device will switch scenes while reading.":
        "Прочитать global и все 4 сцены с устройства?\nВо время чтения устройство будет переключать сцены.",
    "Reading from device": "Чтение с устройства",
    "Reading scene": "Чтение сцены",
    "Write scene": "Записать сцену",
    "Write scene %d «%s» to the device?\n\nThe device's current scene will be replaced with the editor data, then stored into slot %d.":
        "Записать сцену %d «%s» в устройство?\n\nТекущая сцена nanoPAD будет заменена данными из редактора, затем они сохранятся в слот %d.",
    "Writing scene": "Запись сцены",
    "Write everything": "Записать всё",
    "Write global and all 4 scenes to the nanoPAD?\n\nData in the device's internal memory (scene slots 0..3 and global) will be overwritten.":
        "Записать global и все 4 сцены в nanoPAD?\n\nДанные в постоянной памяти устройства (слоты сцен 0..3 и global) будут перезаписаны.",
    "Read global": "Чтение global",
    "Write global": "Записать global",
    "Write the global settings to the nanoPAD?": "Записать глобальные настройки в nanoPAD?",
    "Writing global": "Запись global",
    "Open backup": "Открыть резервную копию",
    "Save backup": "Сохранить резервную копию",
    "Open .nanopad_set": "Открыть .nanopad_set",
    "Save .nanopad_set": "Сохранить .nanopad_set",
    "Open .nanopad_glob": "Открыть .nanopad_glob",
    "Save .nanopad_glob": "Сохранить .nanopad_glob",
    "Save .syx scene dump": "Сохранить .syx дамп сцены",
    "Save .syx global dump": "Сохранить .syx дамп global",
    "Open backup file": "Открыть файл резервной копии",
    "Save backup file": "Сохранить файл резервной копии",
    "Open scene set file": "Открыть файл набора сцен",
    "Save scene set file": "Сохранить файл набора сцен",
    "Open global file": "Открыть файл global",
    "Save global file": "Сохранить файл global",
    "Save SysEx dump": "Сохранить SysEx дамп",
    "Reset scene": "Сброс сцены",
    "Reset current scene %d to the default one?": "Сбросить текущую сцену %d к эталонной (по умолчанию)?",
    "Monitor": "Монитор",
    "error: %r": "ошибка: %r",
    "nanoPAD backup (*.json)": "Резервная копия nanoPAD (*.json)",
    "All files (*)": "Все файлы (*)",
    "KORG Kontrol Editor Scene Set (*.nanopad_set)": "KORG Kontrol Editor Scene Set (*.nanopad_set)",
    "KORG Kontrol Editor Global (*.nanopad_glob)": "KORG Kontrol Editor Global (*.nanopad_glob)",
    "SysEx dump (*.syx)": "SysEx дамп (*.syx)",
    "Open": "Открыть",
    "Save": "Сохранить",
    "AboutTitle": "О программе",
    "Pick a note from the list or type a number or note name (e.g. 60 or C4).":
        "Выберите ноту из списка или введите номер либо название (например, 60 или C4).",
    "Pick a CC number from the list or type a number or CC name.":
        "Выберите номер CC из списка или введите номер либо название контроллера.",
    "about_text": "%s %s\n\nКросс-платформенный конфигуратор KORG nanoPAD (оригинальный, X07840).\n"
                  "Протокол восстановлен по официальному nanoPAD MIDI Implementation и проверен на устройстве.\n\n"
                  "Ядро: korugu (Python). Интерфейс: PySide6 / Qt Widgets.",
}


def set_language(lang: str) -> str:
    """Switch the interface language ('en' or 'ru'); raise ValueError for unknown codes."""
    global _current
    if lang not in LANGUAGES:
        raise ValueError("unsupported language: %r" % (lang,))
    _current = lang
    return _current


def get_language() -> str:
    return _current


def tr(text: str) -> str:
    """Translate an English message key to the current language (English fallback)."""
    if _current == "ru":
        return RU.get(text, text)
    return text
