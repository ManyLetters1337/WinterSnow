# -*- coding: utf-8 -*-
"""Tiny localisation layer for Winter Snow.

English source strings are the keys; tr() returns the Russian text when the Russian UI is active
and falls back to the original string when no translation exists.
To add a language: create another dict (like RU), register it in TABLES and in ui.py's language selector.
"""

LANG = "en"


def detect():
    """UI language of the system: 'ru' for Russian locales, otherwise 'en'."""
    try:
        from PySide6.QtCore import QLocale
        name = QLocale.system().name().lower()
    except Exception:
        import locale
        name = (locale.getdefaultlocale()[0] or "en").lower()
    return "ru" if name.startswith("ru") else "en"


def set_language(code):
    """code: 'auto' | 'en' | 'ru'."""
    global LANG
    if code == "auto":
        code = detect()
    LANG = code if code in TABLES else "en"
    return LANG


def current():
    return LANG


def tr(text):
    table = TABLES.get(LANG)
    return table.get(text, text) if table else text


def design_label(key, default):
    """Vehicle names come from vehicle.py (English) — translate them by design id."""
    if LANG == "ru" and key in RU_DESIGNS:
        return RU_DESIGNS[key]
    return tr(default)


RU_DESIGNS = {
    "truck": "Грузовик",
    "crawler": "Гусеничный",
    "sleigh": "Сани",
    "blower": "Снегоотбрасыватель",
    "tractor": "Трактор",
}

RU = {
    # ── window / sidebar / footer
    "Winter Snow": "Зимний снег",
    "Desktop snowfall": "Снегопад на рабочем столе",
    "Changes are saved automatically": "Изменения сохраняются автоматически",
    "Reset to defaults": "Сбросить настройки",
    "Done": "Готово",

    # ── units
    " s": " с",
    " px/s": " px/с",
    " fps": " кадр/с",

    # ── Snowfall
    "Snowfall": "Снегопад",
    "How much snow falls, and how fast.": "Сколько снега идёт и как быстро.",
    "Amount & motion": "Количество и движение",
    "Intensity": "Интенсивность",
    "0 = clear sky, 100 = blizzard.": "0 — ясное небо, 100 — метель.",
    "Density at 100 %": "Плотность при 100 %",
    "Snowflakes on a 1080p screen at full intensity.": "Число снежинок на экране 1080p при полной интенсивности.",
    "Fall speed": "Скорость падения",
    "Flutter": "Покачивание",
    "Side-to-side drifting of each flake.": "Дрейф каждой снежинки из стороны в сторону.",

    # ── Snowflakes
    "Snowflakes": "Снежинки",
    "What the flakes look like.": "Как выглядят снежинки.",
    "Appearance": "Внешний вид",
    "Flake style": "Стиль снежинок",
    "Natural mix": "Естественная смесь",
    "Soft dots": "Мягкие точки",
    "Crystals": "Кристаллы",
    "Natural mixes specks, fluffy clumps, six-armed crystals and blurry near flakes.":
        "Естественный стиль смешивает крупинки, пушистые хлопья, шестилучевые кристаллы и размытые ближние снежинки.",
    "Smallest flake": "Наименьшая снежинка",
    "Largest flake": "Наибольшая снежинка",
    "Crystal detail shows from about 6 px.": "Детали кристаллов видны примерно от 6 px.",
    "Opacity": "Непрозрачность",
    "Blue tint": "Голубой оттенок",

    # ── Wind
    "Wind": "Ветер",
    "A steady breeze plus random gusts.": "Постоянный ветерок и случайные порывы.",
    "Constant wind": "Постоянный ветер",
    "Direction & strength": "Направление и сила",
    "Negative blows left, positive blows right.": "Отрицательные значения — ветер влево, положительные — вправо.",
    "Random wind events": "Случайные порывы ветра",
    "At random moments the wind picks a direction, a strength and a duration.":
        "В случайные моменты ветер выбирает направление, силу и длительность.",
    "Enable random gusts": "Включить случайные порывы",
    "Max gust strength": "Макс. сила порыва",
    "Pause between gusts – min": "Пауза между порывами — мин.",
    "Pause between gusts – max": "Пауза между порывами — макс.",
    "Gust duration – min": "Длительность порыва — мин.",
    "Gust duration – max": "Длительность порыва — макс.",
    "Blow a gust now": "Подуть сейчас",
    "Wind: –": "Ветер: –",
    "Wind: {arrow} {speed} px/s": "Ветер: {arrow} {speed} px/с",
    "  · gust": "  · порыв",

    # ── Snow cover
    "Snow cover": "Снежный покров",
    "How snow piles up on windows and the taskbar.": "Как снег ложится на окна и панель задач.",
    "Accumulation": "Накопление",
    "Maximum pile height": "Максимальная высота сугроба",
    "0 turns accumulation off.": "0 отключает накопление.",
    "Unevenness of drifts": "Неровность сугробов",
    "Low = smooth blanket, high = lumpy drifts.": "Низкое значение — гладкое покрывало, высокое — бугристые сугробы.",
    "Accumulation speed": "Скорость накопления",
    "Melting speed": "Скорость таяния",
    "Where snow settles": "Где оседает снег",
    "On top of windows": "На верхней кромке окон",
    "Piles ride along with the window and crumble off when it is moved fast.":
        "Сугробы движутся вместе с окном и осыпаются, если его быстро перетаскивать.",
    "On the taskbar": "На панели задач",

    # ── Snowplow
    "Snowplow": "Снегоуборщик",
    "A little vehicle clears the snow off the taskbar from time to time - across every monitor.":
        "Время от времени маленькая машина расчищает снег с панели задач — на всех мониторах.",
    "Design": "Модель",
    "Every design has a festive edition with Christmas lights and a trailer or sled carrying a tree.":
        "У каждой модели есть праздничная версия с рождественской гирляндой и прицепом или санями с ёлкой.",
    "Vehicle": "Машина",
    "Random each time": "Случайная каждый раз",
    "Schedule": "Расписание",
    "Enable the snowplow": "Включить снегоуборщик",
    "It only drives out while snow is visible and the desktop isn't fully covered.":
        "Выезжает, только пока виден снег и рабочий стол не закрыт полностью.",
    "Edition": "Версия",
    "Auto": "Авто",
    "Regular": "Обычная",
    "Festive": "Праздничная",
    "Random": "Случайно",
    "Auto = festive edition from December 1 to January 10.": "Авто — праздничная версия с 1 декабря по 10 января.",
    "Drives by every – min": "Проезжает каждые — мин.",
    "Drives by every – max": "Проезжает каждые — макс.",
    "Start when the pile is at least": "Выезжать, когда сугроб не ниже",
    "Compared with the snow on the taskbar.": "Сравнивается со снегом на панели задач.",
    "Send the snowplow now": "Отправить снегоуборщик",
    "Body colour": "Цвет кузова",
    "Auto uses each design's own colour.": "Авто — собственный цвет каждой модели.",
    "Size": "Размер",
    "Speed": "Скорость",
    "Direction": "Направление",
    "Left → right": "Слева направо",
    "Right → left": "Справа налево",
    "Blade clears": "Отвал убирает",
    "How much of the snow the blade removes.": "Какую долю снега убирает отвал.",
    "Flashing beacon": "Мигалка",
    "Festive edition": "Праздничная версия",
    "The Christmas edition wears lights and pulls a trailer (or sled) with a decorated tree.":
        "Рождественская версия украшена гирляндой и тянет прицеп (или сани) с наряженной ёлкой.",
    "Tree trailer": "Прицеп с ёлкой",
    "Light colours": "Цвета гирлянды",
    "Classic": "Классические",
    "Warm white": "Тёплый белый",
    "Cool white": "Холодный белый",
    "Blink speed": "Скорость мигания",

    # ── Interaction
    "Interaction": "Взаимодействие",
    "How snow reacts to windows and the mouse.": "Как снег реагирует на окна и мышь.",
    "Windows": "Окна",
    "Snow only on the bare desktop": "Снег только на пустом рабочем столе",
    "Windows hide the snow; a maximized window hides all of it.":
        "Окна скрывают снег; развёрнутое окно скрывает его целиком.",
    "Crumbling when windows move": "Осыпание при движении окон",
    "How easily a snow cap falls off a window you drag.": "Насколько легко снежная шапка слетает с перетаскиваемого окна.",
    "Mouse": "Мышь",
    "Snow reacts to the mouse": "Снег реагирует на мышь",
    "Flakes swirl away and the cursor sweeps piles clean.": "Снежинки разлетаются, а курсор сметает сугробы.",
    "Radius": "Радиус",
    "Force": "Сила",

    # ── System
    "System": "Система",
    "Appearance and performance.": "Внешний вид и производительность.",
    "Theme": "Тема",
    "Dark": "Тёмная",
    "Light": "Светлая",
    "Language": "Язык",
    "Interface language. Auto follows Windows.": "Язык интерфейса. «Авто» — как в Windows.",
    "Performance": "Производительность",
    "Frame rate limit": "Ограничение частоты кадров",
    "Lower = less CPU.": "Меньше — ниже нагрузка на процессор.",
    "Switch off when the desktop is covered": "Отключать, когда рабочий стол закрыт",
    "No drawing and almost no CPU while windows hide everything.":
        "Нет отрисовки и почти нет нагрузки на процессор, пока окна всё закрывают.",
    "Startup": "Запуск",
    "Start with Windows": "Запускать вместе с Windows",

    # ── tray menu
    "Settings…": "Настройки…",
    "Pause": "Пауза",
    "Send the snowplow": "Отправить снегоуборщик",
    "Blow a gust of wind": "Подуть порывом ветра",
    "Shake snow off": "Стряхнуть снег",
    "Quit": "Выход",

    # ── snowplow status
    "Driving now": "Едет сейчас",
    "Switched off": "Выключен",
    "Scheduled": "По расписанию",
    "Next run in %d:%02d": "Следующий выезд через %d:%02d",
    "Waiting for snow…": "Ждёт снега…",
}

TABLES = {"en": None, "ru": RU}
