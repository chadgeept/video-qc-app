from PySide6.QtCore import QBuffer, QByteArray
from PySide6.QtGui import QImageReader

from video_qc.ui.app import make_app
from video_qc.ui.icon import SIZES, windows_icon


def test_the_windows_icon_has_every_size():
    # With only one size, Windows shrinks it to fit the taskbar and it looks blurry.
    app = make_app()
    data = QByteArray(windows_icon())
    buffer = QBuffer(data)
    buffer.open(QBuffer.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer, b"ico")
    sizes = []
    for number in range(reader.imageCount()):
        reader.jumpToImage(number)
        picture = reader.read()
        middle = picture.width() // 2
        assert picture.pixelColor(middle, middle).alpha() == 255
        sizes.append(picture.width())
    assert sizes == list(SIZES)
    del app
