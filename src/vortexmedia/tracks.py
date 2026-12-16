"""Per-stream metadata for the audio and subtitle menu."""
import logging
from concurrent.futures import ThreadPoolExecutor
from html import escape

from .localization import tr
from PySide6.QtCore import QLocale, Qt, QTimer, Signal, Slot
from PySide6.QtMultimedia import QMediaMetaData as Key

from .design import PopupMenu


# Serialize MediaInfo requests without blocking the window when it closes.
_reader = ThreadPoolExecutor(max_workers=1)


def read_tracks(path):
    from pymediainfo import MediaInfo
    with path.open("rb") as stream:
        info = MediaInfo.parse(stream)
    return info.audio_tracks, info.text_tracks


class TrackReader(QTimer):
    """Keep Qt's metadata available while reading the extra fields."""
    changed = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.request = None
        self.details = None
        self.timeout.connect(self.collect)

    def load(self, path):
        if self.request:
            self.request.cancel()
        self.details = None
        self.request = _reader.submit(read_tracks, path)
        self.start(50)

    def collect(self):
        if not self.request.done():
            return
        self.stop()
        request, self.request = self.request, None
        try:
            self.details = request.result()
        except Exception:
            logging.exception("Cannot read additional track information")
            return
        self.changed.emit()


def clean(value):
    return " ".join(str(value or "").split())


def language_name(language):
    if not language or language in (QLocale.AnyLanguage, QLocale.C):
        return ""
    if language == QLocale.English:
        return tr("Английский")
    if language == QLocale.Russian:
        return tr("Русский")
    if language == QLocale.Chinese:
        return tr("Китайский")
    native = QLocale(language).nativeLanguageName()
    return native[:1].upper() + native[1:]


def track_label(data, extra, audio):
    language = data.value(Key.Language)
    if extra and extra.language:
        code = clean(extra.language).split("-")[0]
        other = QLocale.codeToLanguage(code)
        if language in (None, QLocale.AnyLanguage, QLocale.C):
            language = other
        elif other != QLocale.AnyLanguage and language != other:
            # Stream ordering can differ between parsers.
            extra = None
    title = clean(data.stringValue(Key.Title) or (extra and extra.title))
    lang = language_name(language)
    if lang and title.casefold() in (lang.casefold(), data.stringValue(Key.Language).casefold()):
        title = ""
    name = " · ".join(filter(None, (title, lang))) or tr("Дорожка")
    if not audio:
        fmt = clean(extra and extra.format)
        if extra and extra.codec_id == "S_TEXT/UTF8":
            fmt = "SubRip"
        return name, fmt

    codec = clean(extra and extra.format) or data.stringValue(Key.AudioCodec)
    codec = {"AC3": "Dolby Digital", "AC-3": "Dolby Digital",
             "EAC3": "Dolby Digital Plus", "E-AC-3": "Dolby Digital Plus",
             "Unspecified": ""}.get(codec, codec)
    channels = ""
    if extra and extra.channel_s:
        count = clean(extra.channel_s)
        if count.isdecimal() and len(count) <= 2:
            lfe = int("LFE" in clean(extra.channel_layout).split())
            channels = f"{int(count)-lfe}.{lfe}" if extra.channel_layout else f"{count} " + tr("кан.")
    bitrate = ""
    # Matroska can store only a per-track BPS tag, especially for AAC.
    for rate in (data.value(Key.AudioBitRate), extra and extra.bit_rate, extra and extra.bps):
        try:
            kbps = round(int(rate) / 1000)
        except (TypeError, ValueError, OverflowError):
            continue
        if kbps > 0:
            bitrate = f"{kbps} " + tr("кбит/с")
            break
    sound = " ".join(filter(None, (codec, channels)))
    return name, " · ".join(filter(None, (sound, bitrate)))


class TrackMenu(PopupMenu):
    def __init__(self, parent, reader):
        super().__init__(parent)
        self.reader = reader
        self.rows = []
        reader.changed.connect(self.refresh)

    def label(self, action, name, details):
        # Reserve space for the checkmark, padding and the right-hand column.
        self.ensurePolished()
        metrics = self.fontMetrics()
        width = max(250, min(320, self.parent().width() - 370))
        short = name
        if metrics.horizontalAdvance(name) > width:
            short = metrics.elidedText(name, Qt.ElideMiddle, width)
        text = short + ("\t" + details if details else "")
        action.setText(text.replace("&", "&&"))
        if short != name:
            self.setToolTipsVisible(True)
            action.setToolTip(f"<qt>{escape(name)}</qt>")

    def section(self, title, tracks, active, setter, audio):
        self.heading(title)
        if not tracks:
            self.addAction(tr("Нет встроенных дорожек")).setEnabled(False)
        for i, data in enumerate(tracks):
            action = self.addAction("")
            action.setCheckable(True)
            action.setChecked(i == active)
            action.triggered.connect(lambda _, n=i: setter(n))
            self.rows.append((action, data, i, len(tracks), audio))

    @Slot()
    def refresh(self):
        corner = self.geometry().bottomRight()
        for action, data, index, count, audio in self.rows:
            streams = self.reader.details[0 if audio else 1] if self.reader.details else []
            extra = streams[index] if len(streams) == count else None
            name, details = track_label(data, extra, audio)
            self.label(action, f"{index+1}. {name}", details)
        if self.isVisible():
            self.resize(self.sizeHint())
            self.move(corner - self.rect().bottomRight())
