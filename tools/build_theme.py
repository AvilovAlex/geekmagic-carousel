import argparse
import ipaddress
import json
import os
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description="Build the five-screen GeekMagic theme.")
parser.add_argument("mac_ip", type=ipaddress.IPv4Address)
parser.add_argument("--output", type=Path, default=BASE / "build/Daily Carousel.stheme")
args = parser.parse_args()
tools = Path(os.environ["SMALLTV_SOURCE"]).resolve() / "tools"
sys.path[:0] = [str(tools), str(BASE)]
import theme_pack
import theme_font
from calendar_source import ENCODE, ALLOWED

source = BASE / 'build/theme-source'
(source / 'images').mkdir(parents=True, exist_ok=True)

mono = Path('/System/Library/Fonts/Supplemental/Courier New Bold.ttf')
font_file = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
palette = ['#FFCD7D', '#9DE0F4', '#BEF697', '#E3BEFF', '#74E7C1']
page_seconds = 10
ink, muted, card = '#F5F7FF', '#B0BED1', '#1B2C43'
background = '#101B2B'

layers = []

def show(page):
    start = page * page_seconds
    return [{'source': 'time.secondOfDay', 'every': len(palette) * page_seconds,
             'in': [[start, start + page_seconds - 1]],
             'missing': page == 0}]

def frame(page, title, extra):
    frame = Image.new('RGB', (240, 240), background)
    draw = ImageDraw.Draw(frame)

    def label(x, y, value, size=10, color=muted):
        draw.text((x, y), value, font=ImageFont.truetype(font_file, size), fill=color, anchor='lt')

    def panel(left, top, right, bottom):
        draw.rounded_rectangle((left, top, right, bottom), radius=10, fill=card)

    label(14, 14, title, 19, ink)
    for dot in range(len(palette)):
        x = 184 + 9*dot
        draw.ellipse((x, 19, x+4, 23), fill=palette[page] if dot == page else '#445872')
    extra(label, panel)
    filename = f'images/page{page}.png'
    frame.quantize(colors=16, dither=Image.Dither.NONE).convert('RGB').save(source / filename)
    layers.append(dict(id=f'page{page}', type='image', x=0, y=0, source=filename, show=show(page)))

def live(page, key, x, y, value, size=16, color=ink, cyrillic=False):
    layer = dict(id=key, type='text', x=x, y=y, value=value, color=color, show=show(page))
    layer.update(font='calendar' if cyrillic else None)
    if not cyrillic:
        layer.pop('font')
        layer.update(size=size)
    layers.append(layer)

def diary_canvas(label, panel):
    panel(12, 47, 228, 155)
    label(25, 128, 'ЧАСЫ : МИНУТЫ')
    for x, text in ((12,'СОН С НОЧИ'), (86,'ПРОШЛЫЙ СОН'), (160,'КОРМЛЕНИЕ')):
        panel(x, 164, x+68, 216)
        label(x+5, 175, text, 8)
    label(14, 224, 'ОБНОВЛЕНО', 8)

frame(0, os.environ.get("GEEKMAGIC_DIARY_TITLE", "Дневник"), diary_canvas)
live(0, 'baby-status', 24, 58, '{b.status}', color=palette[0], cyrillic=True)
live(0, 'baby-timer', 22, 77, '{b.timer}', 48, palette[0])
for key, x in (('today', 19), ('last', 93), ('feeding', 167)):
    live(0, 'baby-'+key, x, 188, '{b.'+key+'}', 14)
live(0, 'baby-updated', 78, 221, '{b.updated}', 11)

def weather_canvas(label, panel):
    panel(12, 46, 228, 120)
    label(23, 58, 'МЕСТНОЕ ВРЕМЯ', 9)
    panel(12, 130, 228, 225)
    label(24, 204, 'ОЩУЩАЕТСЯ', 9)

frame(1, 'Время и погода', weather_canvas)
live(1, 'clock', 22, 70, '{HH}:{MM}', 39, palette[1])
live(1, 'temperature', 23, 141, '{w.temp}', 31)
live(1, 'feels', 100, 200, '{w.feels}', 20)
live(1, 'condition', 24, 180, '{w.condition}', color=palette[1], cyrillic=True)

def codex_canvas(label, panel):
    for y, caption in ((45, '5 ЧАСОВ'), (137, '7 ДНЕЙ')):
        panel(12, y, 228, y+83)
        label(24, y+11, caption, 11)
        label(135, y+47, 'ДО СБРОСА', 8)
    label(14, 226, 'ОСТАТОК ЛИМИТА', 9)

frame(2, 'Лимиты Codex', codex_canvas)
live(2, 'short', 23, 70, '{w.short}', 39, palette[2])
live(2, 'week', 23, 162, '{w.week}', 39, palette[2])
live(2, 'short-reset', 134, 105, '{w.short_reset}', 14)
live(2, 'week-reset', 134, 197, '{w.week_reset}', 14)

def calendar_canvas(label, panel):
    panel(12, 43, 228, 112)
    label(151, 57, 'ДО ВСТРЕЧИ', 9)
    label(152, 71, 'ЧАСЫ : МИН', 8)
    panel(12, 171, 116, 223)
    panel(124, 171, 228, 223)
    label(22, 178, 'ВСТРЕЧ СЕГОДНЯ', 8)
    label(134, 178, 'ЕЩЁ ВПЕРЕДИ', 8)

frame(3, 'Рабочие встречи', calendar_canvas)
live(3, 'meeting-timer', 22, 56, '{c.timer}', 32, palette[3])
live(3, 'meeting-start', 25, 91, '{c.when}', color=muted, cyrillic=True)
for i in range(1, 4):
    live(3, f'meeting-line{i}', 15, 117+(i-1)*16, '{c.l'+str(i)+'}', cyrillic=True)
live(3, 'today-total', 22, 194, '{c.total}', 23)
live(3, 'today-left', 134, 194, '{c.left}', 23, palette[3])

def aff_canvas(label, panel):
    panel(12, 44, 228, 114)
    label(24, 55, 'ЗАКРЫТО / ВСЕГО', 10)
    for x, y, caption in ((12, 126, 'К ВЫПОЛНЕНИЮ'), (124, 126, 'В РАБОТЕ'),
                          (12, 181, 'НА РЕВЬЮ'), (124, 181, 'ТЕСТИРОВАНИЕ')):
        panel(x, y, x+104, y+47)
        label(x+10, y+9, caption, 9)

frame(4, 'Спринт AFF', aff_canvas)
live(4, 'sprint', 14, 30, '{a.sprint}', 10, palette[4])
live(4, 'period', 130, 30, '{a.period}', 9, muted)
live(4, 'completion', 21, 68, '{a.completion}', 28, palette[4])
live(4, 'aff-top', 22, 151, '{a.top}', cyrillic=True)
live(4, 'aff-bottom', 22, 206, '{a.bottom}', cyrillic=True)
layers.append(dict(id='aff-progress', type='shape', shape='rectangle', x=22, y=103,
                   width=1, height=4, fill=palette[4], show=show(4),
                   bind={'width': {'source': 'a.progress', 'input': [0, 100], 'output': [0, 196]}}))

sources = [('b', 'diary', 20, 'status timer today last feeding updated'),
           ('w', 'clockdata', 20, 'temp feels condition short week short_reset week_reset'),
           ('c', 'calendar', 20, 'when timer l1 l2 l3 total left'),
           ('a', 'aff', 30, 'sprint period completion progress top bottom')]

manifest = {'spec':2, 'theme':{'id':'daily-carousel','name':'Daily Carousel','author':'GeekMagic Carousel','version':'1.1.1'},
            'display': {'width':240,'height':240,'background':background},
            'data':[dict(id=id, url=f'http://{args.mac_ip}:8796/{path}', interval=interval,
                         fields=[dict(id=field, path=field) for field in fields.split()])
                    for id,path,interval,fields in sources],
            'layers':layers}
(source/'theme.json').write_text(json.dumps(manifest,separators=(',',':')))

# The device accepts printable ASCII fields. Remap ASCII slots for Cyrillic glyphs in the bitmap font.
reverse = {ord(slot): ord(letter) for letter, slot in ENCODE.items()}
class CalendarFont(theme_font.TrueType):
    def _cmap(self):
        lookup = super()._cmap()
        return lambda code: lookup(reverse.get(code, code))

theme_font.TrueType = CalendarFont
glyphs = ''.join(sorted(ALLOWED | set(ENCODE.values())))
bitmap = theme_font.compile_font(mono.read_bytes(), 15, glyphs, '?')
assert max(bitmap[14+8*i] for i in range(bitmap[7])) * 20 <= 224
theme_pack.build_font = lambda _, name: bitmap if name == 'calendar' else None
package = theme_pack.build(source)
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_bytes(package)
print(f'{len(layers)} layers, {len(package)} bytes')
