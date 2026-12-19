"""UI strings. Russian is the source language and fallback for older installs."""


LANGUAGES = {"ru": "Русский", "en": "English", "zh_CN": "简体中文"}
_language = "ru"
_translator = None


def language():
    return _language


def set_language(code):
    from PySide6.QtCore import QCoreApplication, QLibraryInfo, QTranslator
    global _language, _translator
    if _translator is not None and code == _language:
        return
    _language = code if code in LANGUAGES else "ru"
    app = QCoreApplication.instance()
    if _translator:
        app.removeTranslator(_translator)
    _translator = QTranslator()
    if _language != "en" and _translator.load(
            "qtbase_" + _language, QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(_translator)


def tr(source):
    if _language == "ru" or source not in _MESSAGES:
        return source
    english, chinese = _MESSAGES[source]
    return english if _language == "en" else chinese


_MESSAGES = {
    "Эквалайзер": ("Equalizer", "均衡器"),
    "Предустановка": ("Preset", "预设"),
    "Ровно": ("Flat", "平直"),
    "Своя": ("Custom", "自定义"),
    "Вкл.": ("On", "开启"),
    "Откл.": ("Off", "关闭"),
    "Сбросить": ("Reset", "重置"),
    "Речь": ("Voice", "人声"),
    "Кино": ("Cinema", "电影"),
    "Бас": ("Bass", "低音"),
    "дБ": ("dB", "dB"),
    "Гц": ("Hz", "Hz"),
    "кГц": ("kHz", "kHz"),
    "Эквалайзер недоступен. Используется обычный звук.": (
        "Equalizer unavailable. Using standard audio.", "均衡器不可用，使用标准音频。"),
    "Проверить обновления": ("Check for updates", "检查更新"),
    "Проверка обновлений…": ("Checking for updates…", "正在检查更新…"),
    "Не удалось проверить обновления. Открыть страницу релизов?": (
        "Could not check for updates. Open the releases page?", "无法检查更新。要打开发行页面吗？"),
    "Открыть GitHub": ("Open GitHub", "打开 GitHub"),
    "Установлена актуальная версия {version}.": ("Version {version} is up to date.", "当前版本 {version} 已是最新版本。"),
    "Доступна версия {new}. Установлена {old}.": (
        "Version {new} is available. You have {old}.", "新版本 {new} 可用。当前版本为 {old}。"),
    "Скачать": ("Download", "下载"),
    "Позже": ("Later", "稍后"),
    "Не удалось открыть браузер.": ("Could not open the browser.", "无法打开浏览器。"),
    "Пропустить заставку": ("Skip opening", "跳过片头"),
    "Пропускать заставки автоматически": ("Skip openings automatically", "自动跳过片头"),
    "Перемотка": ("Seek", "跳转"),
    "Пробел": ("Space", "空格"),
    "Пуск / пауза": ("Play / Pause", "播放 / 暂停"),
    "Открыть файл": ("Open file", "打开文件"),
    "5 с / удержание — быстрее": ("5 s / hold to seek faster", "跳转 5 秒，长按快进或快退"),
    "Плейлист": ("Playlist", "播放列表"),
    "Сменить видео": ("Previous / Next", "上一个 / 下一个"),
    "Озвучка и субтитры": ("Audio and subtitles", "音轨和字幕"),
    "На 10 секунд": ("Seek 10 seconds", "跳转 10 秒"),
    "На весь экран": ("Full screen", "全屏"),
    "Громкость": ("Volume", "音量"),
    "Мини-плеер": ("Mini player", "迷你播放器"),
    "Без звука": ("Mute", "静音"),
    "Поверх окон": ("Always on top", "置顶"),
    "Скорость / сброс": ("Speed / Reset", "播放速度 / 重置"),
    "Выйти из режима": ("Exit mode", "退出当前模式"),
    "Горячие клавиши": ("Keyboard shortcuts", "快捷键"),
    "Закрыть плеер": ("Quit player", "退出播放器"),
    "Закрыть справку": ("Close help", "关闭帮助"),
    "Перетащите сюда видео или плейлист": ("Drop a video or playlist here", "将视频或播放列表拖到此处"),
    "Звук (M)": ("Mute / Unmute (M)", "静音 / 取消静音 (M)"),
    "Предыдущее (Ctrl+←)": ("Previous (Ctrl+←)", "上一个 (Ctrl+←)"),
    "Пауза / Старт (Пробел)": ("Play / Pause (Space)", "播放 / 暂停 (空格)"),
    "Следующее (Ctrl+→)": ("Next (Ctrl+→)", "下一个 (Ctrl+→)"),
    "Озвучка и субтитры (T)": ("Audio and subtitles (T)", "音轨和字幕 (T)"),
    "Плейлист (P)": ("Playlist (P)", "播放列表 (P)"),
    "На весь экран (F)": ("Full screen (F)", "全屏 (F)"),
    "Меню": ("Menu", "菜单"),
    "Закрыть плеер (Ctrl+Q)": ("Quit player (Ctrl+Q)", "退出播放器 (Ctrl+Q)"),
    "Обычный режим (Ctrl+M)": ("Restore window (Ctrl+M)", "恢复窗口 (Ctrl+M)"),
    "Не удалось открыть настройки Windows.": ("Could not open Windows settings.", "无法打开 Windows 设置。"),
    "Воспроизведение": ("Playback", "播放"),
    "Скорость": ("Speed", "播放速度"),
    "Поверх всех окон": ("Always on top", "始终置顶"),
    "Плеер": ("Player", "播放器"),
    "Язык интерфейса": ("Interface language", "界面语言"),
    "Приложения по умолчанию Windows…": ("Windows default apps…", "Windows 默认应用…"),
    "Закрыть": ("Quit", "退出"),
    "Открыть": ("Open", "打开"),
    "Не удалось открыть видео. Проверьте доступ, кодек и целостность файла.": ("Could not open video. Check file access, codec support and file integrity.", "无法打开视频。请检查文件权限、编解码器支持和文件完整性。"),
    "Файл недоступен": ("File unavailable", "文件不可用"),
    "Нет поддерживаемой видеодорожки": ("No supported video track", "没有支持的视频轨道"),
    "Озвучка": ("Audio", "音轨"),
    "Субтитры": ("Subtitles", "字幕"),
    "Внешние": ("External", "外挂"),
    "Отключить субтитры": ("Turn off subtitles", "关闭字幕"),
    "Загрузить субтитры…": ("Load subtitles…", "加载字幕…"),
    "Текст": ("Text", "文本"),
    "Нет текста": ("No subtitle text found", "未找到字幕文本"),
    "Ошибка субтитров": ("Subtitle error", "字幕错误"),
    "Видео": ("Videos", "视频"),
    "Плейлисты": ("Playlists", "播放列表"),
    "Видео и плейлисты": ("Videos and playlists", "视频和播放列表"),
    "Все файлы": ("All files", "所有文件"),
    "Поддерживаются только локальные файлы": ("Only local files are supported", "仅支持本地文件"),
    "Сетевые адреса в плейлисте не поддерживаются": ("Network URLs in playlists are not supported", "播放列表不支持网络地址"),
    "Формат не поддерживается": ("Unsupported format", "不支持的格式"),
    "Список видео пуст": ("The playlist is empty", "播放列表为空"),
    "С начала": ("Start over", "从头播放"),
    "Продолжить": ("Resume", "继续播放"),
    "ОК": ("OK", "确定"),
    "Продолжить просмотр с {position}?": ("Resume playback from {position}?", "从 {position} 继续播放吗？"),
    "Закрыть плейлист (Esc)": ("Close playlist (Esc)", "关闭播放列表 (Esc)"),
    "Закрыть плейлист": ("Close playlist", "关闭播放列表"),
    "Добавьте видео или папку": ("Add a video or folder", "添加视频或文件夹"),
    "+ Файлы": ("+ Files", "+ 文件"),
    "+ Папка": ("+ Folder", "+ 文件夹"),
    "Сохранить": ("Save", "保存"),
    "Очистить список": ("Clear playlist", "清空列表"),
    "Воспроизвести": ("Play", "播放"),
    "Добавить видео": ("Add videos", "添加视频"),
    "Добавить папку": ("Add folder", "添加文件夹"),
    "В этой папке нет поддерживаемых видео": ("No supported videos in this folder", "此文件夹中没有支持的视频"),
    "Папка": ("Folder", "文件夹"),
    "Английский": ("English", "英语"),
    "Русский": ("Russian", "俄语"),
    "Китайский": ("Chinese", "中文"),
    "Дорожка": ("Track", "轨道"),
    "кан.": ("ch", "声道"),
    "кбит/с": ("kbps", "千比特/秒"),
    "Нет встроенных дорожек": ("No embedded tracks", "没有内置轨道"),
    "Исходное": ("Original", "原始分辨率"),
    "Качество видео": ("Video quality", "视频画质"),
}
