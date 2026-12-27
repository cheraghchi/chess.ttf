# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Outline helpers originally shared with the Night Shift Film prototype."""

from math import hypot

import pathops
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen


PIXELS = """
A 0E11111F111111
B 1E11111E11111E
C 0E11101010110E
D 1E11111111111E
E 1F10101E10101F
F 1F10101E101010
G 0E11101711110F
H 1111111F111111
I 0E04040404040E
J 0702020212120C
K 11121418141211
L 1010101010101F
M 111B1515111111
N 11191915131311
O 0E11111111110E
P 1E11111E101010
Q 0E11111115120D
R 1E11111E141211
S 0F10100E01011E
T 1F040404040404
U 1111111111110E
V 11111111110A04
W 11111115151B11
X 11110A040A1111
Y 11110A04040404
Z 1F01020408101F
a 00000E010F110F
b 10101E1111111E
c 00000E1110110E
d 01010F1111110F
e 00000E111F100E
f 0609081C080808
g 00000F11110F011E
h 10101E11111111
i 04000C0404040E
j 0200060202120C
k 101011121C1211
l 0C04040404040E
m 00001A15151515
n 00001E11111111
o 00000E1111110E
p 00001E11111E1010
q 00000F11110F0101
r 00001619101010
s 00000F100E011E
t 08081E08080906
u 0000111111110F
v 00001111110A04
w 0000111115150A
x 0000110A040A11
y 00001111110F011E
z 00001F0204081F
0 0E11131519110E
1 040C040404040E
2 0E11010204081F
3 1E01010601011E
4 02060A121F0202
5 1F101E0101110E
6 0608101E11110E
7 1F010204080808
8 0E11110E11110E
9 0E11110F01020C
! 04040404040004
" 0A0A0A00000000
# 0A0A1F0A1F0A0A
$ 040F140E051E04
% 19190204081313
& 0C12140C15120D
' 04040800000000
( 02040808080402
) 08040202020408
* 00150E1F0E1500
+ 0004041F040400
, 00000000040408
- 0000001F000000
. 00000000000004
/ 01010204081010
: 00000400000400
= 00001F001F0000
? 0E110102040004
@ 0E11171517100F
[ 0E08080808080E
] 0E02020202020E
^ 040A1100000000
_ 0000000000001F
` 08040000000000
{ 0604041C040406
| 04040404040404
} 0C04040704040C
~ 00000D16000000
… 00000000000015
"""
BITMAPS = dict(line.split() for line in PIXELS.strip().splitlines())
BITMAPS["<"] = "02040810080402"
BITMAPS[">"] = "08040201020408"
BITMAPS[chr(92)] = "10100804020101"
BITMAPS[";"] = "00040000040408"


def polygon(path, points):
    path.moveTo(*points[0])
    for point in points[1:]:
        path.lineTo(*point)
    path.close()


def box(path, x, y, width, height):
    if width > 0 and height > 0:
        polygon(path, [(x, y), (x + width, y), (x + width, y + height), (x, y + height)])


def ellipse(path, x, y, radius_x, radius_y):
    k = 0.5522847498
    path.moveTo(x + radius_x, y)
    path.cubicTo(x + radius_x, y + radius_y * k, x + radius_x * k, y + radius_y, x, y + radius_y)
    path.cubicTo(x - radius_x * k, y + radius_y, x - radius_x, y + radius_y * k, x - radius_x, y)
    path.cubicTo(x - radius_x, y - radius_y * k, x - radius_x * k, y - radius_y, x, y - radius_y)
    path.cubicTo(x + radius_x * k, y - radius_y, x + radius_x, y - radius_y * k, x + radius_x, y)
    path.close()


def stroke(path, points, width):
    radius = width / 2
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        length = hypot(bx - ax, by - ay)
        if length == 0:
            continue
        offset_x, offset_y = -(by - ay) * radius / length, (bx - ax) * radius / length
        polygon(path, [(ax + offset_x, ay + offset_y), (ax - offset_x, ay - offset_y),
                       (bx - offset_x, by - offset_y), (bx + offset_x, by + offset_y)])
    for x, y in points:
        ellipse(path, x, y, radius, radius)


def lettering(path, message, x, baseline, pixel):
    for index, letter in enumerate(message):
        pattern = BITMAPS.get(letter, "")
        for row, offset in enumerate(range(0, len(pattern), 2)):
            mask = int(pattern[offset:offset + 2], 16)
            for column in range(5):
                if mask & (16 >> column):
                    box(path, x + (index * 6 + column) * pixel, baseline + (6 - row) * pixel, pixel, pixel)


def to_glyph(path):
    pen = TTGlyphPen(None)
    pathops.simplify(path).draw(Cu2QuPen(pen, 0.6, reverse_direction=True))
    return pen.glyph()


def name_for(character):
    return f"uni{ord(character):04X}"
