"""Plays a video with its sound."""

from pathlib import Path

from PySide6.QtCore import (
    QIODevice, QObject, Qt, QTimer, QUrl, QVariantAnimation, Signal,
)
from PySide6.QtGui import QImage
from PySide6.QtMultimedia import QAudioOutput, QAudioSink, QMediaPlayer, QVideoFrame
from PySide6.QtMultimediaWidgets import QVideoWidget

TELL = 40  # milliseconds between saying where it is, however many frames there are
SETTLE = 60  # wait this long for a drag along the timeline to pause before jumping
NEAR = 250  # a frame this close to the place asked for is the right one
PATIENCE = 3000  # then play anyway
HUSH = 130  # after a jump, the sound can cut in and out for about this long
RISE = 40  # then bring it in this gently, which is too short to notice


class Silence(QIODevice):
    """Sound with nothing in it, for as long as anyone wants it."""

    def readData(self, most: int) -> bytes:
        return bytes(most)

    def writeData(self, data: bytes) -> int:
        return 0

    def bytesAvailable(self) -> int:
        return 1 << 16

    def isSequential(self) -> bool:
        return True


class Player(QObject):
    """The file is only open while it plays. Windows locks open files, and a student
    needs to be able to export a new version over the old one.

    The frames go straight to the screen, which the graphics card draws. Turning each one
    into a picture here instead was too slow for large videos.

    Going to another place can take a second, because a video can only be read from
    certain frames. It holds still until the right frame is there. Otherwise the sound
    would run ahead, and the picture would rush to catch up.
    """

    started = Signal()  # there is something to see on the screen
    paused = Signal(QImage)  # the last frame it showed
    moved = Signal(float)  # to a time, in seconds
    changed = Signal(bool)  # whether it is playing
    failed = Signal()

    def __init__(self, screen: QVideoWidget, parent: QObject):
        super().__init__(parent)
        self.playing = False
        self.volume = 1.0
        self.begin = 0  # milliseconds
        self.ready = False
        self.showing = False
        self.waiting = False  # for the frame at the place asked for
        self.filling = False  # putting a still on the screen
        self.begun = False  # whether this video has been on the screen yet
        self.player = QMediaPlayer(self)
        self.player.setVideoOutput(screen)
        self.sink = screen.videoSink()
        self.sink.videoFrameChanged.connect(self._show)
        self.clock = QTimer(self)
        self.clock.setInterval(TELL)
        self.clock.timeout.connect(self._tell)
        self.settle = QTimer(self)
        self.settle.setInterval(SETTLE)
        self.settle.setSingleShot(True)
        self.settle.timeout.connect(self._go)
        self.patience = QTimer(self)
        self.patience.setInterval(PATIENCE)
        self.patience.setSingleShot(True)
        self.patience.timeout.connect(self._carry_on)
        self.hush = QTimer(self)
        self.hush.setInterval(HUSH)
        self.hush.setSingleShot(True)
        self.rise = QVariantAnimation(self)
        self.rise.setDuration(RISE)
        self.hush.timeout.connect(self._bring_in_sound)
        self.rise.valueChanged.connect(self._set_volume)
        self.silence = Silence(self)
        self.silence.open(QIODevice.OpenModeFlag.ReadOnly)
        self.awake = None  # plays the silence
        # Queued, because closing a file while Qt is still telling us about it could
        # upset it.
        queued = Qt.ConnectionType.QueuedConnection
        self.player.mediaStatusChanged.connect(self._status, queued)
        self.player.errorOccurred.connect(self._error, queued)

    def play(self, path: Path, seconds: float) -> None:
        self.stop()
        self.begin = round(seconds * 1000)
        self.ready = False
        self.playing = self.waiting = True
        self.begun = False
        # A new one each time, so it follows headphones being plugged in.
        sound = QAudioOutput(self.player)
        sound.setVolume(0)
        self.player.setAudioOutput(sound)
        self._keep_speakers_awake(sound)
        self.player.setSource(QUrl.fromLocalFile(str(path)))
        self.changed.emit(True)

    def seek(self, seconds: float) -> None:
        self.showing = False
        self.clock.stop()
        self.begin = round(seconds * 1000)
        self.waiting = True
        self.patience.stop()
        self._be_quiet()
        self.player.pause()
        if self.ready:
            self.settle.start()

    def fill(self, image: QImage) -> None:
        """Show a still while waiting for the video.

        It goes on the same screen as the video. Swapping to another one can flash.
        """
        if self.waiting and not image.isNull():
            self.filling = True
            self.sink.setVideoFrame(QVideoFrame(image))
            self.filling = False

    def stop(self) -> None:
        """Stop, and let go of the file."""
        if not self.playing:
            return
        if self.showing:
            self._tell()
        frame = self.sink.videoFrame()
        if self.begun and frame.isValid():
            self.paused.emit(frame.toImage())
        self.showing = False
        self.clock.stop()
        self.playing = self.waiting = False
        self.settle.stop()
        self.patience.stop()
        self._be_quiet()
        self.player.stop()
        self.player.setSource(QUrl())
        sound = self.player.audioOutput()
        self.player.setAudioOutput(None)
        sound.deleteLater()
        if self.awake:
            self.awake.stop()
            self.awake.deleteLater()
            self.awake = None
        self.changed.emit(False)

    def _status(self, status: QMediaPlayer.MediaStatus) -> None:
        if not self.playing:
            return
        if status == QMediaPlayer.MediaStatus.LoadedMedia and not self.ready:
            self.ready = True
            self._go()
        elif status == QMediaPlayer.MediaStatus.EndOfMedia and not self.waiting:
            end = self.player.duration() / 1000
            self.stop()
            self.moved.emit(end)

    def _show(self, frame: QVideoFrame) -> None:
        """This runs for every frame, so it has to stay quick."""
        if not self.playing or self.showing or self.filling or not frame.isValid():
            return
        if self.waiting:
            # One from the old place can still arrive.
            if abs(frame.startTime() / 1000 - self.begin) < NEAR and self._is_settled():
                self._carry_on()
        if not self.waiting:
            self.showing = self.begun = True
            self.clock.start()
            self.started.emit()

    def _is_settled(self) -> bool:
        return self.ready and not self.settle.isActive()

    def _go(self) -> None:
        self.player.pause()
        self.player.setPosition(self.begin)
        if self.begin > self.player.duration() - NEAR:
            self._carry_on()  # there may be no frame left to wait for
        else:
            self.patience.start()

    def _carry_on(self) -> None:
        self.waiting = False
        self.patience.stop()
        self.player.play()
        self.hush.start()

    def _be_quiet(self) -> None:
        self.hush.stop()
        self.rise.stop()
        self._set_volume(0)

    def _bring_in_sound(self) -> None:
        self.rise.setStartValue(0.0)
        self.rise.setEndValue(float(self.volume))
        self.rise.start()

    def _set_volume(self, volume: float) -> None:
        if self.player.audioOutput():
            self.player.audioOutput().setVolume(volume)

    def _keep_speakers_awake(self, sound: QAudioOutput) -> None:
        """Send silence along with the video's sound.

        Going to another place stops the video's sound for a moment. Some speakers doze
        off when nothing is sent to them, and then fade back in.
        """
        device = sound.device()
        if not device.isNull():
            self.awake = QAudioSink(device, device.preferredFormat(), self)
            self.awake.start(self.silence)

    def _tell(self) -> None:
        self.moved.emit(self.player.position() / 1000)

    def _error(self, *_) -> None:
        if self.playing:
            self.stop()
            self.failed.emit()
