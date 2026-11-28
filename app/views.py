"""Vector instruments and charts; no device commands in this module."""
import math
import time
from collections import deque
from typing import NamedTuple
from PySide6.QtCore import Qt, QLineF, QRectF, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QLabel, QWidget
TEXT = '#f1f4fa'
MUTED = '#a3aec1'
INPUT = '#7ddafa'
OUTPUT = '#ffc08b'
GREEN = '#8df0bd'
LOW = '#ffac9c'
SURFACE = '#1a2230'
BORDER = '#2c394c'
SKINS = {'original': 'ORIGINAL', 'retro': 'RETRO LCD', 'liquid': 'LIQUID', 'modern': 'MODERN'}
DEFAULT_SKIN = 'modern'
ORIGINAL_STYLE = '''
QWidget#shell { background:#171c23; border:1px solid #6d4a35; border-radius:17px; }
QPushButton { background:#222b33; border-color:#3b4a57; border-radius:7px; }
QPushButton:hover { background:#2b3d4b; border-color:#7196ad; }
QPushButton:checked { background:#173a3d; color:#b4f2e8; border-color:#437a7b; }
QPushButton:checked:disabled { background:#21343a; color:#9bc7c5; border-color:#426068; }
QPushButton#quiet { background:transparent; border-color:transparent; }
QPushButton#quiet:hover { background:#293440; }
QPushButton:focus,QPushButton#quiet:focus { border-color:#7ddafa; }
'''
SKIN_STYLES = {
    'original': ORIGINAL_STYLE,
    'retro': '''
QWidget#shell { background:#24231f; border:1px solid #6c604d; border-radius:15px; }
QPushButton { background:#302d26; border-color:#595040; border-radius:6px; }
QPushButton:checked { background:#42432d; color:#f2e6a9; border-color:#7b7b51; }
QPushButton#quiet { color:#ebd5ad; }
QPushButton#quiet:hover, QPushButton:hover { background:#4b4133; }
''',
    'liquid': '''
QWidget#shell {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 rgba(33,53,76,178),
        stop:.52 rgba(19,23,42,158),stop:1 rgba(48,35,72,168));
    border:1px solid rgba(207,224,255,154); border-radius:24px;
}
QPushButton { background:rgba(221,233,255,31); border-color:rgba(225,236,255,74); border-radius:13px; }
QPushButton:hover, QPushButton#quiet:hover { background:rgba(226,235,255,57); }
QPushButton:checked { background:rgba(173,250,224,42); color:#d5fff1; border-color:#83b9b1; }
QPushButton#quiet { background:transparent; border:1px solid transparent; border-radius:8px; color:#f2f5fd; }
QPushButton#quiet:hover { background:rgba(226,235,255,57); }
QPushButton#quiet:focus { border-color:#b4d5ff; }
''',
}


class SkinPalette(NamedTuple):
    window: str
    card: str
    plot: str
    border: str
    text: str
    muted: str
    incoming: str
    outgoing: str
    charge: str
    low: str


PALETTES = {
    'modern': SkinPalette('#111722', SURFACE, '#151d2a', BORDER, TEXT, MUTED, INPUT, OUTPUT, GREEN, LOW),
    'original': SkinPalette('#111820', '#172634', '#0a1522', '#385064', '#edf7ff',
                            '#acbdcc', '#8bdcff', '#e0ad83', '#96e8ff', '#ffac9c'),
    'retro': SkinPalette('#252119', '#332b1e', '#2e261a', '#68563c', '#f5e4c4',
                         '#d3bd98', '#efbd77', '#f5e2ae', '#f9d388', '#ffc19c'),
    'liquid': SkinPalette('#212740', '#3b4560', '#222d48', '#667998', '#f4f7ff',
                          '#d2daf1', '#a3e8ff', '#e0c2ff', '#b6ffe5', '#ffc0b9'),
}


def skin_stylesheet(skin):
    if skin == DEFAULT_SKIN:
        return ''
    palette = PALETTES[skin]
    dialog = palette.window
    surface = palette.card
    if skin == 'liquid':
        dialog = ('qlineargradient(x1:0,y1:0,x2:1,y2:1,'
                  'stop:0 #344a67,stop:.52 #242b48,stop:1 #423756)')
        surface = ('qlineargradient(x1:0,y1:0,x2:0,y2:1,'
                   'stop:0 rgba(240,247,255,55),stop:1 rgba(196,210,251,22))')
    font_family = 'Consolas' if skin == 'retro' else 'Segoe UI'
    return f'''
QWidget {{ color:{palette.text}; }}
QDialog {{ background:{dialog}; }}
QLabel#muted, QLabel#panelStatus {{ color:{palette.muted}; }}
QLabel#metricValue, QLabel#chargeValue {{ font-family:'{font_family}'; }}
QLabel#metricValue[flow="input"] {{ color:{palette.incoming}; }}
QLabel#metricValue[flow="output"] {{ color:{palette.outgoing}; }}
QWidget#metricCard {{ background:{surface}; border:1px solid {palette.border}; }}
QWidget#trayHeader {{ background:{palette.card}; }}
QLabel#trayTitle {{ color:{palette.charge}; }}
QMenu {{ background:{palette.window}; border:1px solid {palette.border}; }}
QMenu::item:selected {{ background:{palette.card}; }}
QMenu::item:disabled {{ color:{palette.muted}; }}
QMenu::separator {{ background:{palette.border}; }}
QComboBox,QLineEdit,QPlainTextEdit {{ background:{palette.plot}; color:{palette.text}; border-color:{palette.border}; }}
QComboBox QAbstractItemView {{ background:{palette.plot}; selection-background-color:{palette.card}; }}
QToolTip {{ background:{palette.card}; color:{palette.text}; border-color:{palette.border}; }}
QPushButton#primary {{ background:{palette.charge}; color:{palette.window}; }}
QPushButton#primary:hover {{ background:{palette.incoming}; }}
QPushButton#primary:disabled {{ background:{palette.plot}; color:{palette.muted}; }}
QPushButton:disabled {{ background:{palette.plot}; border-color:{palette.border}; color:{palette.muted}; }}
QPushButton:checked:disabled {{ background:{palette.card}; border-color:{palette.border}; color:{palette.charge}; }}
QPushButton#quiet:disabled {{ background:transparent; border-color:transparent; color:{palette.muted}; }}
QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus {{ border-color:{palette.incoming}; }}
''' + SKIN_STYLES[skin]


LCD_SEGMENTS = {
    '0': 'abcdef', '1': 'bc', '2': 'abdeg', '3': 'abcdg', '4': 'bcfg',
    '5': 'acdfg', '6': 'acdefg', '7': 'abc', '8': 'abcdefg', '9': 'abcdfg',
    '-': 'g',
}
LCD_LINES = {
    'a': (.18, .07, .82, .07), 'b': (.90, .15, .90, .41),
    'c': (.90, .59, .90, .85), 'd': (.18, .93, .82, .93),
    'e': (.10, .59, .10, .85), 'f': (.10, .15, .10, .41),
    'g': (.18, .50, .82, .50),
}
STYLE = '''
QWidget { color:#f1f4fa; font-family:'Segoe UI'; font-size:12px; }
QDialog { background:#111722; }
QLabel { background:transparent; border:none; }
QLabel#muted,QLabel#panelStatus { color:#a3aec1; }
QLabel#eyebrow { color:#e1e8f5; font-size:11px; font-weight:600; }
QPushButton { background:#1a2230; border:1px solid #344157; border-radius:9px; padding:7px 10px; font-weight:600; }
QPushButton:hover { background:#252f42; border-color:#687c9b; }
QPushButton:pressed { background:#141c29; }
QPushButton:checked { background:#17342e; color:#bef6d9; border-color:#3c7766; }
QPushButton:disabled { color:#8c99ae; border-color:#2c394c; background:#161e2a; }
QPushButton:checked:disabled { background:#192c29; color:#a0c8b5; border-color:#34554c; }
QPushButton#quiet { background:transparent; border:1px solid transparent; padding:2px 6px; color:#c2cde0; }
QPushButton#quiet:hover { background:#252f42; color:#f1f4fa; }
QPushButton#quiet:disabled { color:#8491a6; }
QPushButton#primary { background:#8df0bd; color:#10271e; border:1px solid transparent; }
QPushButton#primary:hover { background:#b0f7d1; }
QPushButton#primary:disabled { background:#263b38; color:#9cadad; }
QComboBox { background:#1a2230; border:1px solid #344157; border-radius:9px; padding:7px 9px; }
QComboBox QAbstractItemView { background:#1a2230; selection-background-color:#344157; }
QMenu { background:#171f2d; border:1px solid #344157; padding:6px; }
QMenu::item { padding:7px 24px; border-radius:6px; }
QMenu::item:selected { background:#293448; }
QMenu::item:disabled { color:#8c99ae; }
QMenu::separator { height:1px; background:#344157; margin:5px 7px; }
QWidget#trayHeader { background:#222e3f; border-radius:9px; }
QLabel#trayTitle { color:#8df0bd; font-size:14px; font-weight:600; }
QToolTip { background:#252f42; color:#f1f4fa; border:1px solid #596d8b; padding:5px; }
QWidget#shell { background:#111722; border:1px solid #344157; border-radius:20px; }
QWidget#metricCard { background:#1a2230; border:1px solid #2c394c; border-radius:12px; }
QLabel#metricValue[flow="input"] { color:#7ddafa; }
QLabel#metricValue[flow="output"] { color:#ffc08b; }
QLineEdit,QPlainTextEdit { background:#111722; color:#f1f4fa; border:1px solid #344157; border-radius:9px; padding:8px; }
QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus,QPushButton:focus,QPushButton#quiet:focus,QPushButton#primary:focus { border-color:#7ddafa; }
'''

def label(text, name='', size=None):
    item = QLabel(text)
    if name:
        item.setObjectName(name)
    if size:
        item.setStyleSheet(f'font-size:{size}px; font-weight:600;')
    return item

def font(p, pixels, bold=False):
    f = QFont('Segoe UI')
    f.setPixelSize(pixels)
    f.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
    p.setFont(f)


def draw_lcd_number(painter, text, area, color, height):
    height = min(height, area.width() / (len(text) * .68))
    digit_width = height * .53
    step = height * .68
    left = area.center().x() - ((len(text) - 1) * step + digit_width) / 2
    top = area.center().y() - height / 2
    painter.setPen(QPen(QColor(color), height * .113, Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap))
    for digit in text:
        for segment in LCD_SEGMENTS.get(digit, ''):
            x1, y1, x2, y2 = LCD_LINES[segment]
            painter.drawLine(QLineF(left + digit_width * x1, top + height * y1,
                                    left + digit_width * x2, top + height * y2))
        left += step


class InstrumentCluster(QWidget):

    def __init__(self):
        super().__init__()
        self.values = [0.0, 0.0]
        self.targets = [None, None]
        self.soc = None
        self.stale = True
        self.runtime_text = '—'
        self.skin = DEFAULT_SKIN
        self.setAccessibleName('Заряд станції та вхідна і вихідна потужність')
        self.animation = QTimer(self)
        self.animation.setInterval(16)
        self.animation.setTimerType(Qt.TimerType.PreciseTimer)
        self.last_frame = time.perf_counter()
        self.animation.timeout.connect(self.step)

    def set_data(self, soc, input_w, output_w):
        self.soc = soc
        self.targets = [input_w, output_w]
        self.stale = False
        self.setAccessibleDescription(f'Заряд {soc} відсотків. Вхід {input_w} ват. Вихід {output_w} ват.')
        if self.isVisible() and any((abs(v - (t or 0)) > 0.5 for v, t in zip(self.values, self.targets))):
            if not self.animation.isActive():
                self.last_frame = time.perf_counter()
                self.animation.start()
        else:
            self.values = [t or 0 for t in self.targets]
        self.update()

    def step(self):
        now = time.perf_counter()
        alpha = 1-math.exp(-min(.25,now-self.last_frame)/.11)
        self.last_frame = now
        for i in range(2):
            self.values[i] += ((self.targets[i] or 0) - self.values[i]) * alpha
        if not self.isVisible() or all((abs(v - (t or 0)) < 0.5 for v, t in zip(self.values, self.targets))):
            self.values = [t or 0 for t in self.targets]
            self.animation.stop()
        self.update()

    def hideEvent(self, event):
        self.animation.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.skin == 'original':
            self.paint_original(p)
        elif self.skin == 'retro':
            self.paint_retro(p)
        elif self.skin == 'liquid':
            self.paint_liquid(p)
        else:
            self.paint_modern(p)
        p.end()

    def paint_modern(self, p):
        width = self.width()
        height = self.height()
        battery = QColor(MUTED if self.stale else LOW if self.soc is not None and self.soc <= 20 else GREEN)
        left_aligned = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        right_aligned = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        summary_height = height - 54
        right_width = width * .52
        font(p, 11)
        p.setPen(QColor(MUTED))
        p.drawText(QRectF(0, 0, width - right_width, 17), left_aligned, 'Заряд батареї')
        runtime_label = 'Останні дані' if self.stale and self.soc is not None else 'До розряду'
        p.drawText(QRectF(width - right_width, 0, right_width, 17), right_aligned, runtime_label)

        p.setPen(battery)
        value_area_height = summary_height - 16
        font(p, min(43, value_area_height), True)
        soc = '—' if self.soc is None else f'{self.soc}%'
        p.drawText(QRectF(0, 16, width - right_width, value_area_height), left_aligned, soc)
        if runtime_label == 'До розряду':
            font(p, 17, True)
            p.setPen(QColor(MUTED if self.runtime_text == '—' else TEXT))
            p.drawText(QRectF(width - right_width, 16, right_width, value_area_height),
                       right_aligned, self.runtime_text)

        bar = QRectF(0, summary_height, width, 5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(BORDER))
        p.drawRoundedRect(bar, 2.5, 2.5)
        if self.soc:
            bar.setWidth(bar.width() * self.soc / 100)
            p.setBrush(battery)
            p.drawRoundedRect(bar, 2.5, 2.5)

        tile_width = (width - 8) / 2
        for index, (title, color) in enumerate((('Вхід', INPUT), ('Вихід', OUTPUT))):
            left = index * (tile_width + 8)
            p.setPen(QPen(QColor(BORDER), 1))
            p.setBrush(QColor(SURFACE))
            p.drawRoundedRect(QRectF(left + .5, height - 44.5, tile_width - 1, 44), 9, 9)
            p.setPen(QColor(MUTED if self.stale else color))
            font(p, 11)
            p.drawText(QRectF(left + 10, height - 42, tile_width - 20, 16), left_aligned, title)
            p.setPen(QColor(MUTED if self.stale else TEXT))
            font(p, 19, True)
            value = '—' if self.targets[index] is None else f'{self.values[index]:.0f} Вт'
            p.drawText(QRectF(left + 10, height - 26, tile_width - 20, 24), left_aligned, value)

    def paint_original(self, p):
        width, height = self.width(), self.height()
        screen = QRectF(.5, .5, width - 1, height - 1)
        glass = QLinearGradient(0, 0, 0, height)
        glass.setColorAt(0, QColor('#101f30'))
        glass.setColorAt(.43, QColor('#0a1522'))
        glass.setColorAt(1, QColor('#070e17'))
        p.setPen(QPen(QColor('#3a4c60'), 1))
        p.setBrush(glass)
        p.drawRoundedRect(screen, 12, 12)

        center = Qt.AlignmentFlag.AlignCenter
        blue = '#8bdcff'
        annotation = MUTED if self.stale else blue
        digits = MUTED if self.stale else '#f0f9ff'
        charge = MUTED if self.stale else LOW if self.soc is not None and self.soc <= 20 else blue
        gauge_width = min(width * .45, 168)
        column = (width - gauge_width) / 2
        baseline = height * .72
        radius_x = gauge_width / 2 - 8
        radius_y = min(radius_x * .93, baseline - 13)
        arc = QRectF(width / 2 - radius_x, baseline - radius_y, radius_x * 2, radius_y * 2)
        block_count = 15
        active = block_count * (self.soc or 0) / 100
        for index in range(block_count):
            angle = 180 - index * 180 / block_count
            start = (angle - 1) * 16
            span = -(180 / block_count - 2) * 16
            p.setPen(QPen(QColor('#243647'), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            p.drawArc(arc, round(start), round(span))
            fraction = min(1, max(0, active - index))
            if fraction:
                p.setPen(QPen(QColor(charge), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
                p.drawArc(arc, round(start), round(span * fraction))

        charge_row = QRectF(width / 2 - 35, baseline - 32, 60, 29)
        soc = '---' if self.soc is None else str(self.soc)
        draw_lcd_number(p, soc, charge_row, digits, 28)
        font(p, 13, True)
        p.setPen(QColor(annotation))
        p.drawText(QRectF(charge_row.right() - 1, charge_row.top() + 11, 16, 22), center, '%')

        reading_height = min(29, round(height * .28))
        reading_top = height * .31
        for index, title in enumerate(('ВХІД', 'ВИХІД')):
            left = 4 if index == 0 else width - column
            area_width = column - 4
            p.setPen(QColor(annotation))
            font(p, 11, True)
            p.drawText(QRectF(left, reading_top - 14, area_width, 14), center, title)
            value = '---' if self.targets[index] is None else f'{self.values[index]:.0f}'
            reading = QRectF(left + 6, reading_top + 4, area_width - 12, reading_height)
            draw_lcd_number(p, value, reading, digits, reading_height)
            p.setPen(QColor(annotation))
            font(p, 10)
            p.drawText(QRectF(left, reading.bottom() + 4, area_width, 14), center, 'Вт')

        runtime = self.runtime_text
        if self.stale and self.soc is not None:
            runtime = 'Останні дані'
        font(p, 11, True)
        p.setPen(QColor(MUTED if self.stale or runtime == '—' else annotation))
        p.drawText(QRectF(column - 6, height - 22, gauge_width + 12, 16), center, runtime)

    def paint_retro(self, p):
        width, height = self.width(), self.height()
        display = QRectF(.5, .5, width - 1, height - 1)
        p.setBrush(QColor('#30281a'))
        p.setPen(QPen(QColor('#786243'), 1))
        p.drawRoundedRect(display, 9, 9)
        ink = '#fae0a4' if not self.stale else '#bcab91'
        annotation = '#e8ba74' if not self.stale else '#bcab91'
        left = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        baseline = height * .47
        soc = '---' if self.soc is None else str(self.soc)
        charge_width = 16 + 21 * len(soc)
        charge = QRectF(10, 9, charge_width, baseline - 14)
        draw_lcd_number(p, soc, charge, ink, min(33, baseline - 16))
        p.setPen(QColor(annotation))
        font(p, 12, True)
        p.drawText(QRectF(charge.right() + 2, charge.top(), 16, charge.height()), left, '%')
        runtime = 'Останні дані' if self.stale and self.soc is not None else self.runtime_text
        p.drawText(QRectF(charge.right() + 19, 9, width - charge.right() - 30, baseline - 14), right, runtime)

        p.setPen(Qt.PenStyle.NoPen)
        block_count = 10
        active = block_count * (self.soc or 0) / 100
        step = (width - 22) / block_count
        for index in range(block_count):
            block = QRectF(11 + step * index, baseline, step - 3, 5)
            p.fillRect(block, QColor('#534329'))
            fraction = min(1, max(0, active - index))
            if fraction:
                block.setWidth(block.width() * fraction)
                p.fillRect(block, QColor(annotation))

        for index, title in enumerate(('ВХІД · Вт', 'ВИХІД · Вт')):
            reading = QRectF(12 + index * width / 2, baseline + 10, width / 2 - 24,
                             height - baseline - 27)
            value = '----' if self.targets[index] is None else f'{self.values[index]:04.0f}'
            draw_lcd_number(p, value, reading, ink, 25)
            p.setPen(QColor(annotation))
            font(p, 10, True)
            p.drawText(QRectF(reading.left(), reading.bottom(), reading.width(), 17),
                       Qt.AlignmentFlag.AlignCenter, title)

    def paint_liquid(self, p):
        width, height = self.width(), self.height()
        split = width * .56
        hero = QRectF(.5, .5, split - 5, height - 1)
        right_width = width - split - 4
        row_height = (height - 8) / 2
        panes = (hero, QRectF(split + 3, .5, right_width, row_height),
                 QRectF(split + 3, row_height + 7.5, right_width, row_height))
        for pane in panes:
            glass = QLinearGradient(pane.topLeft(), pane.bottomLeft())
            glass.setColorAt(0, QColor(225, 239, 255, 58))
            glass.setColorAt(1, QColor(201, 214, 249, 19))
            p.setBrush(glass)
            p.setPen(QPen(QColor(232, 240, 255, 113), 1))
            p.drawRoundedRect(pane, 17, 17)

        aligned = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        secondary = '#e2eaff'
        digits = secondary if self.stale else '#ffffff'
        charge_color = secondary if self.stale else LOW if self.soc is not None and self.soc <= 20 else '#bcffe5'
        p.setPen(QColor(secondary))
        font(p, 11)
        p.drawText(QRectF(12, 9, split - 24, 17), aligned, 'Заряд батареї')
        p.setPen(QColor(digits))
        font(p, min(44, int(height * .39)), True)
        soc = '—' if self.soc is None else f'{self.soc}%'
        p.drawText(QRectF(12, 25, split - 24, height - 62), aligned, soc)
        p.setPen(Qt.PenStyle.NoPen)
        bar = QRectF(13, height - 34, split - 31, 4)
        p.setBrush(QColor(215, 226, 250, 65))
        p.drawRoundedRect(bar, 2, 2)
        if self.soc:
            bar.setWidth(bar.width() * self.soc / 100)
            p.setBrush(QColor(charge_color))
            p.drawRoundedRect(bar, 2, 2)
        runtime = 'Останні дані' if self.stale and self.soc is not None else self.runtime_text
        p.setPen(QColor(secondary))
        font(p, 11, True)
        p.drawText(QRectF(13, height - 26, split - 30, 18), aligned, runtime)

        for index, title in enumerate(('Вхід', 'Вихід')):
            pane = panes[index + 1]
            p.setPen(QColor(secondary))
            font(p, 11)
            p.drawText(pane.adjusted(12, 3, -10, 18 - pane.height()), aligned, title)
            p.setPen(QColor(digits))
            font(p, min(24, int(row_height * .47)), True)
            value = '—' if self.targets[index] is None else f'{self.values[index]:.0f} Вт'
            p.drawText(pane.adjusted(12, 16, -10, -3), aligned, value)


class PowerHistory(QWidget):

    def __init__(self):
        super().__init__()
        self.samples = deque(maxlen=900)
        self.max_gap = 6
        self.skin = DEFAULT_SKIN
        self.setMinimumHeight(145)
        self.setAccessibleName('Графік вхідної та вихідної потужності за останні 10 хвилин')

    def add(self, timestamp, input_w, output_w):
        self.samples.append((timestamp, input_w, output_w))
        while self.samples and timestamp - self.samples[0][0] > 600:
            self.samples.popleft()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        palette = PALETTES[self.skin]
        box = QRectF(.5, .5, self.width() - 1, self.height() - 1)
        p.setBrush(QColor(palette.plot))
        p.setPen(QPen(QColor(palette.border), 1))
        p.drawRoundedRect(box, 12, 12)
        valid = [s for s in self.samples if s[1] is not None and s[2] is not None]
        if len(valid) < 2:
            font(p, 12)
            p.setPen(QColor(palette.muted))
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, 'Збираю історію потужності…')
            p.end()
            return
        end = self.samples[-1][0]
        ceiling = max(500, math.ceil(max((max(s[1], s[2]) for s in valid)) / 500) * 500)
        plot = box.adjusted(42, 17, -15, -29)
        font(p, 10)
        for fraction in (0, 0.5, 1):
            y = plot.bottom() - fraction * plot.height()
            p.setPen(QPen(QColor(palette.border), 1))
            p.drawLine(int(plot.left()), int(y), int(plot.right()), int(y))
            p.setPen(QColor(palette.muted))
            p.drawText(QRectF(1, y - 8, 35, 16), Qt.AlignmentFlag.AlignRight, f'{ceiling * fraction:g}')
        p.drawText(QRectF(plot.left(), plot.bottom() + 7, 90, 18), '−10 хв')
        p.drawText(QRectF(plot.right() - 70, plot.bottom() + 7, 70, 18), Qt.AlignmentFlag.AlignRight, 'зараз · Вт')
        for index, color in [(1, palette.incoming), (2, palette.outgoing)]:
            path = QPainterPath()
            previous = None
            for sample in self.samples:
                stamp, value = (sample[0], sample[index])
                if value is None:
                    previous = None
                    continue
                x = plot.right() - (end - stamp) / 600 * plot.width()
                y = plot.bottom() - value / ceiling * plot.height()
                if previous is None or stamp - previous > self.max_gap:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)
                previous = stamp
            line_style = Qt.PenStyle.DashLine if index == 1 else Qt.PenStyle.SolidLine
            p.setPen(QPen(QColor(color), 2, line_style,
                          Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
        p.end()
