"""Give the three Anek fonts the same line height.

As published, each script reserves a different amount of room above and below the
letters. In an interface that mixes scripts, lines jump up and down and words
sit too high beside their icons. This changes those measurements and the family
name, and nothing else. The fonts' licence (OFL.txt) allows it.

    pip install fonttools
    python tools/tune_fonts.py FOLDER_WITH_ANEK_TTF_FILES
"""

from __future__ import annotations

import sys
from pathlib import Path

from fontTools.ttLib import TTFont

ABOVE, BELOW = 1.08, 0.44  # of the letter size. The tallest Hindi and Gujarati letters fit.
TARGET = Path(__file__).parent.parent / "ishara/ui/fonts"


def tune(source: Path) -> Path:
    font = TTFont(source)
    unit = font["head"].unitsPerEm
    above, below = round(ABOVE * unit), round(BELOW * unit)
    font["hhea"].ascent, font["hhea"].descent, font["hhea"].lineGap = above, -below, 0
    table = font["OS/2"]
    table.sTypoAscender, table.sTypoDescender, table.sTypoLineGap = above, -below, 0
    table.usWinAscent, table.usWinDescent = above, below
    for record in font["name"].names:
        if record.nameID in (1, 3, 4, 6, 16):
            text = record.toUnicode()
            record.string = text.replace("AnekLatin", "IsharaLatin").replace("AnekDevanagari", "IsharaDevanagari") \
                .replace("AnekGujarati", "IsharaGujarati").replace("Anek", "Ishara")
    target = TARGET / source.name.replace("Anek", "Ishara")
    font.save(target)
    return target


if __name__ == "__main__":
    for path in sorted(Path(sys.argv[1]).glob("Anek*.ttf")):
        print(tune(path).name)
