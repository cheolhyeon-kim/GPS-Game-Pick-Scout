"""Character images.

By default the images in static/characters/{key}_{tier}.png / .webp / _hover.webp are used (idle and gesture).
They were cut from a character sheet generated with ChatGPT (OpenAI) by tools/cut_sheet.py and animated (not MIT-licensed).
If the images are missing, the 2D SVG drawing below is used instead.

--- 2D SVG fallback below. All of it is original artwork drawn for this project.

Each character is a chibi figure assembled from parts.
8 characters x 3 classes (base, 1st, 2nd) = 24 variants. Outfits and gear change with each class,
and the 2nd class gets an aura and sparkles.

Canvas is 200 wide x 240 tall (head drawn at 1.2x, body at 0.8x for a 2-heads-tall look). Head centre (100, 80), left hand (61, 177), right hand (139, 177).
"""
from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path

from .config import PERSONAS

INK = "#2B2523"
O = f'stroke="{INK}" stroke-width="3.5" stroke-linejoin="round" stroke-linecap="round"'
GOLD = "#F2C14E"
WHITE = "#FFFFFF"


# ------------------------------------------------------------------ drawing helpers
def path(d: str, fill: str, extra: str = "") -> str:
    return f'<path d="{d}" fill="{fill}" {O} {extra}/>'


def line(d: str, width: float = 3.0, color: str = INK) -> str:
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>'


def circle(cx, cy, r, fill, extra: str = "") -> str:
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" {O} {extra}/>'


def ellipse(cx, cy, rx, ry, fill, extra: str = "") -> str:
    return f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}" {O} {extra}/>'


def rect(x, y, w, h, fill, rx: float = 3, extra: str = "") -> str:
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" {O} {extra}/>'


def limb(x1, y1, x2, y2, color, width: float = 14) -> str:
    """Outlined limbs: a coloured stroke over a thick ink stroke."""
    d = f"M{x1} {y1} L{x2} {y2}"
    return line(d, width + 7, INK) + line(d, width, color)


# ------------------------------------------------------------------ hair
HAIR_BACK = {
    "bob": "M60 78 Q58 40 100 38 Q142 40 140 78 L142 114 Q130 120 122 110 L78 110 Q70 120 58 114 Z",
    "long": "M58 80 Q56 40 100 38 Q144 40 142 80 L145 116 Q134 124 124 116 L76 116 Q66 124 55 116 Z",
    "pony": "M134 62 Q166 70 156 122 Q148 100 136 88 Z",
}
HAIR_FRONT = {
    "short": "M63 82 Q60 42 100 40 Q140 42 137 82 Q130 64 116 60 Q108 70 96 62 Q84 70 72 64 Q66 70 63 82Z",
    "spiky": "M63 84 Q58 54 68 46 L70 32 L84 42 L92 26 L103 40 L115 27 L120 42 L134 34 L132 50 Q142 60 137 84 "
             "Q130 64 116 62 Q106 70 94 62 Q82 70 70 64 Z",
    "messy": "M62 84 Q56 46 84 40 Q92 30 104 38 Q124 32 132 48 Q144 58 138 84 Q132 66 122 62 L118 70 L110 60 "
             "Q102 70 92 62 L86 70 L80 62 Q68 68 62 84Z",
    "bob": "M64 80 Q62 44 100 42 Q138 44 136 80 Q120 64 100 62 Q80 64 64 80Z",
    "long": "M63 86 Q60 42 100 40 Q140 42 137 86 Q128 60 106 56 Q90 74 63 86Z",
    "pony": "M63 84 Q60 42 100 40 Q140 42 137 82 Q124 58 102 58 Q86 72 63 84Z",
    "neat": "M63 80 Q60 42 100 40 Q140 42 137 80 Q136 62 122 54 Q100 64 80 56 Q68 62 63 80Z",
    "undercut": "M66 72 Q64 40 102 38 Q138 40 136 70 Q128 58 112 56 Q96 62 80 56 Q70 60 66 72Z",
}


# ------------------------------------------------------------------ face
def face(expr: str) -> str:
    """Big eyes (two highlights) + small mouth + blush."""
    blush = ('<ellipse cx="73" cy="98" rx="8" ry="4.6" fill="#FF8FA3" opacity=".55"/>'
             '<ellipse cx="127" cy="98" rx="8" ry="4.6" fill="#FF8FA3" opacity=".55"/>')

    def eye(cx):
        return (f'<ellipse cx="{cx}" cy="87" rx="7" ry="9" fill="{INK}"/>'
                f'<ellipse cx="{cx}" cy="91" rx="5" ry="4" fill="#6B4A3A" opacity=".55"/>'
                f'<circle cx="{cx + 2.4}" cy="83" r="2.9" fill="#fff"/><circle cx="{cx - 2.6}" cy="91.5" r="1.3" fill="#fff"/>')

    open_eyes = eye(85) + eye(115)
    brows = line("M78 73 Q85 70 91 72", 2.6) + line("M109 72 Q115 70 122 73", 2.6)
    mouth = line("M96 101 Q100 105 104 101", 2.8)
    if expr == "fierce":  # determined look (raised brows only)
        return blush + open_eyes + line("M77 70 L92 75", 3) + line("M108 75 L123 70", 3) + line("M95 102 Q100 105 106 100", 2.8)
    if expr == "grin":
        return (blush + open_eyes + brows
                + f'<path d="M93 99 Q100 109 107 99 Z" fill="#C2505A" stroke="{INK}" stroke-width="2.4" stroke-linejoin="round"/>')
    if expr == "calm":
        return blush + open_eyes + line("M78 73 L91 72", 2.6) + line("M109 72 L122 73", 2.6) + line("M97 101 L103 101", 2.8)
    if expr == "sleepy":
        return (blush + line("M78 88 Q85 94 92 88", 3) + line("M108 88 Q115 94 122 88", 3)
                + line("M78 74 Q85 71 91 73", 2.4) + line("M109 73 Q115 71 122 74", 2.4)
                + f'<ellipse cx="100" cy="102" rx="3" ry="2.4" fill="#C2505A" stroke="{INK}" stroke-width="2"/>')
    return blush + open_eyes + brows + mouth


# ------------------------------------------------------------------ shared decorations
def aura(color: str) -> str:
    return (f'<defs><radialGradient id="aura-{color[1:]}" cx="50%" cy="50%" r="50%">'
            f'<stop offset="0" stop-color="{color}" stop-opacity=".55"/><stop offset="1" stop-color="{color}" stop-opacity="0"/>'
            f'</radialGradient></defs><circle cx="100" cy="118" r="98" fill="url(#aura-{color[1:]})"/>')


def sparkle(x, y, s=1.0, color=GOLD) -> str:
    d = f"M{x} {y - 9 * s} Q{x + 1.5 * s} {y - 1.5 * s} {x + 9 * s} {y} Q{x + 1.5 * s} {y + 1.5 * s} {x} {y + 9 * s} " \
        f"Q{x - 1.5 * s} {y + 1.5 * s} {x - 9 * s} {y} Q{x - 1.5 * s} {y - 1.5 * s} {x} {y - 9 * s}Z"
    return f'<path d="{d}" fill="{color}" stroke="{INK}" stroke-width="2" stroke-linejoin="round"/>'


def sparkles() -> str:
    return sparkle(34, 52, 1.1) + sparkle(168, 40, 0.8) + sparkle(172, 140, 0.9, WHITE)


def cape(color: str, trim: str | None = None) -> str:
    out = path("M72 130 Q46 190 52 222 L148 222 Q154 190 128 130 Q100 140 72 130Z", color)
    if trim:
        out += line("M53 218 L147 218", 5, trim)
    return out


def belt(y=170, color="#5A3E2B", buckle=GOLD) -> str:
    return (f'<path d="M70 {y} Q100 {y + 6} 130 {y}" fill="none" stroke="{INK}" stroke-width="11" stroke-linecap="round"/>'
            f'<path d="M70 {y} Q100 {y + 6} 130 {y}" fill="none" stroke="{color}" stroke-width="6" stroke-linecap="round"/>'
            + rect(94, y - 2, 12, 10, buckle, 2))


# ------------------------------------------------------------------ props (held items)
def blaster(big=False, glow=False) -> str:
    """Cartoon ray gun (right hand)."""
    body = "#5E6B7D" if not big else "#3B4252"
    out = rect(118, 160, 46 if big else 36, 16, body, 7) + rect(128, 172, 12, 18, body, 3)
    out += circle(162 if big else 152, 168, 5, "#7FE3FF" if glow else "#9AA5B4")
    if glow:
        out += '<circle cx="162" cy="168" r="12" fill="#7FE3FF" opacity=".35"/>'
    return out


def sword(glow=False) -> str:
    blade = "#FFF4C2" if glow else "#E6EAF0"
    out = '<circle cx="140" cy="130" r="30" fill="#FFF4C2" opacity=".35"/>' if glow else ""
    return (out + path("M135 170 L135 104 L140 94 L145 104 L145 170 Z", blade) + rect(127, 168, 26, 6, GOLD, 3)
            + rect(136, 174, 8, 18, "#6B4226", 2))


def shield(gold=False) -> str:
    return (path("M38 152 L84 152 Q86 186 61 202 Q36 186 38 152Z", "#3D6FB5" if not gold else "#2C5AA0")
            + path("M61 160 L68 174 L61 190 L54 174Z", GOLD))


def staff() -> str:
    return line("M139 120 L139 222", 9, INK) + line("M139 120 L139 222", 4.5, "#9C6B43") + circle(139, 118, 6, "#9C6B43")


def torch(glow=False) -> str:
    flame = path("M140 128 Q126 148 140 162 Q154 148 140 128Z", "#FF9F45") + path("M140 140 Q133 152 140 160 Q147 152 140 140Z", "#FFE08A")
    halo = '<circle cx="140" cy="148" r="26" fill="#FFB347" opacity=".3"/>' if glow else ""
    return halo + rect(135, 160, 10, 34, "#7A4E2D", 2) + flame


def map_scroll() -> str:
    return (rect(40, 166, 34, 24, "#F3E3BC", 3) + line("M47 174 L58 172 L66 180", 2.4, "#C0392B")
            + circle(42, 178, 5, "#E0C98F") + circle(72, 178, 5, "#E0C98F"))


def compass() -> str:
    return circle(146, 176, 11, WHITE) + path("M146 168 L150 176 L146 184 L142 176Z", "#E5484D")


def lantern() -> str:
    return ('<circle cx="146" cy="190" r="24" fill="#FFE08A" opacity=".45"/>'
            + line("M139 172 L146 178", 3) + rect(136, 178, 20, 26, "#FFE9A8", 4) + rect(134, 174, 24, 6, "#6B4FA0", 2)
            + rect(134, 202, 24, 5, "#6B4FA0", 2))


def notebook() -> str:
    return rect(42, 160, 28, 34, "#F7F3E8", 2) + line("M48 170 L64 170 M48 177 L64 177 M48 184 L58 184", 2.2, "#8A8F98")


def pencil() -> str:
    return path("M134 186 L152 150 L158 153 L140 189 Z", "#F5C84B") + path("M134 186 L136 180 L140 189Z", INK)


def chess_king() -> str:
    return (path("M134 196 L158 196 L154 186 L138 186Z", WHITE) + path("M139 186 Q136 170 146 164 Q156 170 153 186Z", WHITE)
            + line("M146 152 L146 162 M141 157 L151 157", 3))


def feather_fan() -> str:
    return (path("M140 176 Q118 140 128 116 Q146 104 164 116 Q172 140 140 176Z", "#FBF7EF")
            + line("M140 174 L132 124 M140 174 L146 118 M140 174 L158 126", 2) + rect(136, 172, 8, 20, "#7A4E2D", 2))


def hammer() -> str:
    return rect(136, 156, 8, 40, "#9C6B43", 2) + rect(124, 146, 32, 14, "#8A93A3", 3)


def blueprint() -> str:
    return rect(36, 168, 50, 14, "#5C8DD6", 6) + circle(38, 175, 7, "#A8C5F0") + line("M50 175 L80 175", 1.8, WHITE)


def tablet_holo() -> str:
    holo = ('<g opacity=".8"><path d="M128 150 L128 126 L138 126 L138 150 M142 150 L142 114 L152 114 L152 150 '
            'M156 150 L156 132 L166 132 L166 150" fill="#9BE7FF" stroke="#2BB3E0" stroke-width="2"/></g>')
    return holo + rect(126, 158, 42, 28, "#2F3640", 4) + rect(130, 162, 34, 20, "#7FD6F5", 2)


def mug(steam=True) -> str:
    out = rect(130, 166, 22, 24, "#FFFFFF", 4) + path("M152 172 Q162 176 152 186", "none") + rect(133, 172, 16, 5, "#F08A8A", 2)
    if steam:
        out += line("M136 160 Q132 152 138 146 M146 160 Q142 152 148 146", 2.6, "#B8B0A6")
    return out


def cat() -> str:
    """A cat held in the arms (in front of the body)."""
    return (path("M80 150 Q78 132 88 130 L92 138 L108 138 L112 130 Q122 132 120 150 Q122 176 100 178 Q78 176 80 150Z", "#F5A65B")
            + line("M92 152 Q94 155 96 152 M104 152 Q106 155 108 152", 2.4) + line("M98 158 Q100 161 102 158", 2.2)
            + line("M86 166 L94 164 M114 164 L106 166", 2, "#C9772E"))


def racing_helmet() -> str:
    return (circle(52, 170, 20, "#E5484D") + path("M38 164 Q52 154 68 162 L68 172 Q52 168 38 174Z", "#2F3640")
            + line("M36 182 Q52 190 68 182", 3, WHITE))


def car_key() -> str:
    return rect(134, 172, 12, 18, "#2F3640", 4) + circle(140, 168, 5, "none") + circle(140, 180, 2.4, "#E5484D", 'stroke-width="1"')


def trophy() -> str:
    return ('<circle cx="146" cy="128" r="26" fill="#FFE08A" opacity=".45"/>'
            + path("M132 112 L160 112 Q160 140 146 144 Q132 140 132 112Z", GOLD)
            + path("M132 118 Q120 118 124 130 Q128 136 134 134", "none") + path("M160 118 Q172 118 168 130 Q164 136 158 134", "none")
            + rect(142, 144, 8, 12, GOLD, 1) + rect(134, 156, 24, 8, "#8B5E3C", 2) + line("M146 150 L146 176", 6, INK))


def pennant(big=False, royal=False) -> str:
    top = 40 if big else 120
    pole = line(f"M139 {top} L139 222", 9, INK) + line(f"M139 {top} L139 222", 4.5, GOLD if royal else "#9C6B43")
    flag_color = "#8C3B4A" if not royal else "#B22E3A"
    if big:
        flag = path(f"M142 {top + 4} L188 {top + 4} L188 {top + 64} L165 {top + 52} L142 {top + 64}Z", flag_color)
        flag += path(f"M165 {top + 18} L171 {top + 30} L165 {top + 42} L159 {top + 30}Z", GOLD)
    else:
        flag = path(f"M142 {top + 2} L176 {top + 12} L142 {top + 24}Z", flag_color)
    top_cap = circle(139, top - 2, 5, GOLD) if big else ""
    return pole + flag + top_cap


# ------------------------------------------------------------------ hats and headwear
def headband(color, gold=False) -> str:
    out = path("M62 68 Q100 52 138 68 L138 78 Q100 62 62 78Z", color)
    out += path("M136 70 L160 64 L156 74 Z", color) + path("M136 74 L158 84 L148 88 Z", color)
    if gold:
        out += circle(100, 64, 5, GOLD)
    return out


def safari_hat(feather=False) -> str:
    out = ellipse(100, 52, 54, 10, "#D9C29A") + path("M70 52 Q72 18 100 16 Q128 18 130 52Z", "#D9C29A")
    out += path("M71 44 Q100 50 129 44 L130 52 Q100 58 70 52Z", "#7A4E2D")
    if feather:
        out += path("M124 46 Q150 4 160 14 Q146 24 130 46Z", "#E5484D") + line("M130 44 L154 14", 1.8, "#7A2020")
    return out


def hood(color) -> str:
    return path("M56 92 Q50 30 100 28 Q150 30 144 92 Q140 120 126 126 Q136 98 130 72 Q118 50 100 50 Q82 50 70 72 Q64 98 74 126 Q60 120 56 92Z", color)


def hard_hat(color, gold=False) -> str:
    out = path("M62 62 Q64 26 100 24 Q136 26 138 62Z", color) + rect(54, 58, 92, 9, color, 4)
    out += line("M100 26 L100 58", 4, INK) + line("M100 26 L100 58", 2, "#FFFFFF" if not gold else "#FFF4C2")
    return out


def bicorne() -> str:
    return (path("M50 58 Q100 0 150 58 Q100 46 50 58Z", "#1F2A44") + line("M56 55 Q100 44 144 55", 3.5, GOLD)
            + circle(100, 36, 6, GOLD))


def cap_backwards(color) -> str:
    return path("M62 62 Q64 32 100 30 Q136 32 138 62 Q100 54 62 62Z", color) + path("M58 60 L42 66 L60 68Z", color) + circle(100, 31, 3.5, WHITE)


def laurel() -> str:
    leaves = ""
    for i in range(5):
        y = 70 - i * 7
        leaves += ellipse(64 + i * 3, y, 7, 4, "#5BAA5F", f'transform="rotate(-40 {64 + i * 3} {y})"')
        leaves += ellipse(136 - i * 3, y, 7, 4, "#5BAA5F", f'transform="rotate(40 {136 - i * 3} {y})"')
    return leaves


def crown() -> str:
    return (path("M70 52 L64 20 L84 34 L100 12 L116 34 L136 20 L130 52Z", GOLD)
            + circle(100, 36, 5, "#E5484D", 'stroke-width="2"') + circle(80, 44, 3.5, "#4FA3E0", 'stroke-width="2"')
            + circle(120, 44, 3.5, "#4FA3E0", 'stroke-width="2"'))


def earbuds() -> str:
    return circle(62, 88, 5, WHITE) + circle(138, 88, 5, WHITE) + line("M62 93 Q70 118 96 124 M138 93 Q130 118 104 124", 2, "#E5E5E5")


def glasses() -> str:
    return (f'<circle cx="85" cy="87" r="12" fill="#fff" fill-opacity=".25" stroke="{INK}" stroke-width="3"/>'
            f'<circle cx="115" cy="87" r="12" fill="#fff" fill-opacity=".25" stroke="{INK}" stroke-width="3"/>'
            + line("M97 86 L103 86", 3))


# ------------------------------------------------------------------ outfits per character
def spec(key: str, tier: int) -> dict:
    """Part settings per character and class."""
    s = {"skin": "#F6CBA8", "hair": "#3B2A22", "hair_style": "short", "expr": "smile",
         "top": "#CCCCCC", "sleeve": None, "legs": "#4B5563", "shoes": "#2F2A28",
         "back": "", "torso_over": "", "under_hand": "", "front": "", "hat": "", "face_extra": ""}

    if key == "charger":  # Action: Recruit -> Charger -> Warlord
        s.update(skin="#F1C29B", hair="#2E211B", hair_style="spiky", expr="fierce", legs="#4A5240")
        if tier == 0:
            s.update(top="#7D8C52")
            s["torso_over"] = line("M90 128 Q100 150 110 128", 2, "#C9CED6") + rect(96, 146, 8, 11, "#C9CED6", 2)
        elif tier == 1:
            s.update(top="#7D8C52", hat=headband("#E5484D"))
            s["torso_over"] = (path("M76 132 Q100 140 124 132 L122 186 Q100 192 78 186Z", "#4F5A35")
                               + rect(82, 160, 14, 12, "#6B7647", 2) + rect(104, 160, 14, 12, "#6B7647", 2))
            s["under_hand"] = blaster()
        else:
            s.update(top="#B9C3CF", sleeve="#8E99A8", hat=headband("#E5484D", gold=True), back=cape("#C0392B", GOLD))
            s["torso_over"] = (path("M76 132 Q100 142 124 132 L122 186 Q100 194 78 186Z", "#D5DCE5")
                               + line("M78 150 Q100 158 122 150", 3, GOLD) + path("M100 148 L106 160 L100 172 L94 160Z", GOLD)
                               + ellipse(72, 136, 14, 10, "#D5DCE5") + ellipse(128, 136, 14, 10, "#D5DCE5"))
            s["under_hand"] = blaster(big=True, glow=True)

    elif key == "explorer":  # RPG: Apprentice Explorer -> Explorer -> Legendary Pathfinder
        s.update(skin="#FFDCC2", hair="#8A5A3B", hair_style="pony", legs="#A68A5B", shoes="#6B4226")
        vest = path("M76 132 Q86 140 94 134 L94 190 L78 188Z", "#9C6B43") + path("M124 132 Q114 140 106 134 L106 190 L122 188Z", "#9C6B43")
        if tier == 0:
            s.update(top="#EFE6D2", torso_over=vest + line("M80 132 L120 186", 4, "#6B4226"))
            s["under_hand"] = map_scroll()
        elif tier == 1:
            s.update(top="#EFE6D2", torso_over=vest + belt(176), hat=safari_hat())
            s["under_hand"] = map_scroll() + compass()
        else:
            s.update(top="#EFE6D2", sleeve="#6B4FA0", hat=safari_hat(feather=True))
            s["back"] = path("M72 132 Q60 190 64 224 L136 224 Q140 190 128 132Z", "#5A3F8C")
            s["torso_over"] = (path("M74 130 Q86 140 94 134 L96 200 L72 198Z", "#6B4FA0")
                               + path("M126 130 Q114 140 106 134 L104 200 L128 198Z", "#6B4FA0")
                               + line("M76 196 L94 196 M106 196 L126 196", 3, GOLD) + belt(176))
            s["under_hand"] = map_scroll() + lantern()

    elif key == "adventurer":  # Adventure: Wanderer -> Adventurer -> Legendary Hero
        s.update(skin="#E9B88F", hair="#2D2D3A", hair_style="messy", expr="grin", legs="#5C4A3A", shoes="#4A3528")
        if tier == 0:
            s.update(top="#A08060", sleeve="#8B6B4A", hat=hood("#8B6B4A"))
            s["back"] = path("M70 128 Q52 190 60 220 L140 220 Q148 190 130 128Z", "#7A5C3E")
            s["torso_over"] = path("M84 126 L100 140 L116 126", "none")
            s["under_hand"] = staff()
        elif tier == 1:
            s.update(top="#4E8A55", torso_over=belt(172))
            s["back"] = rect(118, 124, 32, 54, "#E08A3C", 10) + rect(122, 150, 24, 12, "#C46E25", 4)
            s["hat"] = path("M62 66 Q100 50 138 66 L138 74 Q100 60 62 74Z", "#E5484D")
            s["under_hand"] = torch()
        else:
            s.update(top="#3D6FB5", sleeve="#2C5AA0", back=cape("#2FA39A", GOLD))
            s["torso_over"] = (line("M76 140 Q100 150 124 140", 3.5, GOLD) + belt(172)
                               + path("M100 146 L106 156 L100 166 L94 156Z", "#7FE3FF"))
            s["hat"] = path("M62 66 Q100 50 138 66 L138 74 Q100 60 62 74Z", GOLD)
            s["under_hand"] = shield(gold=True) + sword(glow=True)

    elif key == "strategist":  # Strategy: Aide -> Strategist -> Grand Tactician
        s.update(skin="#FFE0C7", hair="#1F2A44", hair_style="neat", expr="calm", legs="#3A4256", face_extra=glasses())
        if tier == 0:
            s.update(top="#F7F7F7")
            s["torso_over"] = path("M96 128 L104 128 L106 160 L100 168 L94 160Z", "#2F4A7A")
            s["under_hand"] = notebook() + pencil()
        elif tier == 1:
            s.update(top="#2F4A7A")
            s["torso_over"] = (path("M90 126 L100 140 L110 126", "#F7F7F7") + circle(100, 152, 2.8, GOLD, 'stroke-width="1.5"')
                               + circle(100, 166, 2.8, GOLD, 'stroke-width="1.5"') + circle(100, 180, 2.8, GOLD, 'stroke-width="1.5"')
                               + rect(66, 128, 18, 7, GOLD, 3) + rect(116, 128, 18, 7, GOLD, 3))
            s["under_hand"] = notebook() + chess_king()
        else:
            s.update(top="#1F2A44", sleeve="#1F2A44", hat=bicorne())
            s["back"] = path("M70 130 Q52 190 56 224 L144 224 Q148 190 130 130Z", "#14203A")
            s["torso_over"] = (path("M74 130 L100 150 L126 130 L124 200 L76 200Z", "#24345A")
                               + line("M76 132 L100 152 L124 132", 3.5, GOLD) + line("M100 152 L100 200", 3, GOLD))
            s["legs"] = "#14203A"
            s["under_hand"] = feather_fan()

    elif key == "builder":  # Simulation: Apprentice Carpenter -> Builder -> City Planner
        s.update(skin="#F1C29B", hair="#B5651D", hair_style="short", legs="#4A78B5", shoes="#6B4226")
        overalls = (path("M78 150 L122 150 L124 192 L76 192Z", "#4A78B5") + line("M82 150 L80 130 M118 150 L120 130", 5, "#4A78B5")
                    + circle(84, 152, 3, GOLD, 'stroke-width="1.5"') + circle(116, 152, 3, GOLD, 'stroke-width="1.5"'))
        if tier == 0:
            s.update(top="#F5C84B", torso_over=overalls)
            s["under_hand"] = hammer()
        elif tier == 1:
            s.update(top="#F5C84B", hat=hard_hat("#F5C84B"))
            s["torso_over"] = (overalls + path("M76 132 Q86 138 92 134 L92 186 L78 184Z", "#F28C28")
                               + path("M124 132 Q114 138 108 134 L108 186 L122 184Z", "#F28C28")
                               + line("M78 160 L92 160 M108 160 L122 160", 4, "#E8EEF2"))
            s["under_hand"] = blueprint() + hammer()
        else:
            s.update(top="#3A3F4B", sleeve="#3A3F4B", legs="#2D313A", shoes="#1E1E1E", hat=hard_hat(GOLD, gold=True))
            s["torso_over"] = (path("M90 126 L100 146 L110 126", WHITE) + path("M97 134 L103 134 L105 164 L100 170 L95 164Z", "#C0392B")
                               + line("M90 128 L100 160 L110 128", 2.5, "#2A2E37"))
            s["under_hand"] = blueprint() + tablet_holo()

    elif key == "chiller":  # Casual: Stroller -> Chiller -> Zen Master
        s.update(skin="#FFDCC2", hair="#5B3A29", hair_style="long", expr="sleepy", legs="#B8BEC8", shoes="#F7F7F7")
        if tier == 0:
            s.update(top="#8FD3B6", hat=earbuds())
            s["torso_over"] = path("M84 164 L116 164 L114 180 L86 180Z", "#7CC2A4") + line("M94 128 L92 146 M106 128 L108 146", 2.5, WHITE)
        elif tier == 1:
            s.update(top="#FBF3E4", sleeve="#E3CDA8")
            s["torso_over"] = (path("M74 130 Q86 138 94 132 L94 192 L76 190Z", "#E3CDA8")
                               + path("M126 130 Q114 138 106 132 L106 192 L124 190Z", "#E3CDA8")
                               + circle(90, 160, 2.4, "#8B6B4A", 'stroke-width="1"') + circle(90, 174, 2.4, "#8B6B4A", 'stroke-width="1"'))
            s["under_hand"] = mug()
        else:
            s.update(top="#F2D1DC", sleeve="#F2D1DC", legs="#F2D1DC", shoes="#FFFFFF")
            s["back"] = (path("M68 128 Q44 186 50 222 L150 222 Q156 186 132 128Z", "#7BAFD4")
                         + line("M62 160 L138 160 M56 190 L144 190 M84 136 L74 220 M116 136 L126 220", 3, "#A9CBE6"))
            s["front"] = cat()
            s["hat"] = path("M70 50 Q100 30 130 50", "none") + ellipse(124, 50, 9, 6, "#FFB3C7")
    elif key == "racer":  # Racing/Sports: Rookie Driver -> Racer -> Champion
        s.update(skin="#D9A07A", hair="#151515", hair_style="undercut", expr="grin", legs="#2F3640", shoes="#E5484D")
        stripes = line("M86 130 L86 192 M114 130 L114 192", 4, WHITE)
        if tier == 0:
            s.update(top="#7FB8E6", hat=cap_backwards("#E5484D"))
            s["torso_over"] = line("M100 130 L100 192", 2.5, "#4A78B5")
            s["under_hand"] = car_key()
        elif tier == 1:
            s.update(top="#3BA7E0", legs="#3BA7E0", torso_over=stripes + rect(104, 140, 16, 10, "#F5C84B", 2) + belt(172, "#2F3640", "#C9CED6"))
            s["under_hand"] = racing_helmet()
        else:
            s.update(top="#FBF7EF", legs="#FBF7EF", sleeve="#FBF7EF", hat=laurel())
            s["torso_over"] = (line("M86 130 L86 192 M114 130 L114 192", 4, GOLD) + rect(92, 140, 16, 12, "#E5484D", 2)
                               + belt(172, "#2F3640"))
            s["under_hand"] = racing_helmet() + trophy()

    elif key == "guildmaster":  # MMO: Guild Member -> Guildmaster -> Alliance Leader
        s.update(skin="#F6C9A4", hair="#C9A227", hair_style="long", legs="#5A3E2B", shoes="#3B2A22")
        emblem = path("M100 146 L110 156 L100 170 L90 156Z", GOLD)
        if tier == 0:
            s.update(top="#8C3B4A", torso_over=circle(100, 154, 7, GOLD) + belt(176))
            s["under_hand"] = pennant()
        elif tier == 1:
            s.update(top="#8C3B4A", sleeve="#9AA5B4")
            s["torso_over"] = (ellipse(72, 136, 13, 9, "#C9CED6") + ellipse(128, 136, 13, 9, "#C9CED6")
                               + path("M84 132 L116 132 L114 196 L86 196Z", "#B04A5C") + emblem + belt(178))
            s["under_hand"] = pennant(big=True)
        else:
            s.update(top="#B22E3A", sleeve="#B22E3A", hat=crown())
            s["back"] = cape("#9E1F2C", WHITE) + line("M60 212 L60 214 M80 212 L80 214 M120 212 L120 214 M140 212 L140 214", 4, INK)
            s["torso_over"] = (path("M70 130 Q80 124 90 128 L88 150 Q78 146 70 150Z", WHITE)
                               + path("M130 130 Q120 124 110 128 L112 150 Q122 146 130 150Z", WHITE)
                               + emblem + belt(178, "#5A3E2B"))
            s["under_hand"] = pennant(big=True, royal=True)
    return s


# ------------------------------------------------------------------ assembly
def avatar_svg(key: str, tier: int = 1, size: int = 180, animate: bool = True) -> str:
    """Character SVG string. tier: 0 base, 1 first class, 2 second class."""
    tier = max(0, min(2, int(tier)))
    s = spec(key, tier)
    sleeve = s["sleeve"] or s["top"]
    bob = ('<animateTransform attributeName="transform" type="translate" values="0 0;0 -4;0 0" dur="2.8s" '
           'repeatCount="indefinite" calcMode="spline" keySplines=".4 0 .6 1;.4 0 .6 1"/>') if animate else ""
    # 2 heads tall: shrink the body around the feet (0.8) and enlarge the head around the face centre (1.2).
    body_tf = 'transform="translate(100 226) scale(0.8) translate(-100 -226)"'
    head_tf = 'transform="translate(0 11) translate(100 82) scale(1.2) translate(-100 -82)"'
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -14 200 254" width="{size}" height="{size * 1.27:.0f}">',
        aura(PERSONAS[key]["color"]) if tier == 2 else "",
        f'<ellipse cx="100" cy="228" rx="46" ry="7" fill="{INK}" opacity=".15"/>',
        f"<g>{bob}",
        f'<g {body_tf}>',
        s["back"],
        limb(91, 190, 89, 212, s["legs"]), limb(109, 190, 111, 212, s["legs"]),
        ellipse(87, 218, 12, 6.5, s["shoes"]), ellipse(113, 218, 12, 6.5, s["shoes"]),
        path("M72 128 Q100 120 128 128 Q134 160 128 194 Q100 200 72 194 Q66 160 72 128Z", s["top"]),
        s["torso_over"],
        s["under_hand"],
        limb(76, 134, 62, 172, sleeve), limb(124, 134, 138, 172, sleeve),
        circle(61, 177, 8.5, s["skin"]), circle(139, 177, 8.5, s["skin"]),
        s["front"],
        "</g>",
        f'<g {head_tf}>',
        path(HAIR_BACK[s["hair_style"]], s["hair"]) if s["hair_style"] in HAIR_BACK else "",
        circle(63, 88, 6.5, s["skin"]), circle(137, 88, 6.5, s["skin"]),
        ellipse(100, 82, 38, 35, s["skin"]),
        face(s["expr"]),
        path(HAIR_FRONT[s["hair_style"]], s["hair"]),
        s["face_extra"],
        s["hat"],
        "</g>",
        "</g>",
        sparkles() if tier == 2 else "",
        "</svg>",
    ]
    return "".join(parts)


ASSET_DIR = Path(__file__).resolve().parents[1] / "static" / "characters"
STATIC_URL = "app/static/characters"  # Streamlit static file path (.streamlit/config.toml: enableStaticServing)


@lru_cache(maxsize=64)
def _file_uri(key: str, tier: int) -> str | None:
    path = ASSET_DIR / f"{key}_{tier}.png"
    if path.exists():
        return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()
    return None


def avatar_data_uri(key: str, tier: int = 1, size: int = 180) -> str:
    """Still image as a data URI (static/characters/{key}_{tier}.png, else the 2D SVG)."""
    tier = max(0, min(2, int(tier)))
    return _file_uri(key, tier) or (
        "data:image/svg+xml;base64," + base64.b64encode(avatar_svg(key, tier, size).encode()).decode())


def has_motion(key: str, tier: int) -> bool:
    return (ASSET_DIR / f"{key}_{tier}.webp").exists() and (ASSET_DIR / f"{key}_{tier}_hover.webp").exists()


def avatar_html(key: str, tier: int = 1, width: int = 180, cls: str = "", alt: str = "", lazy: bool = False) -> str:
    """Animated character: idle loop (.webp) normally, gesture (_hover.webp) on hover or tap.

    Falls back to the still image if the animated files are missing. CSS lives in app.py (.av rules).
    """
    tier = max(0, min(2, int(tier)))
    height = round(width * 1.25)
    size = f'width="{width}" height="{height}"'
    if not has_motion(key, tier):
        return f'<img class="{cls}" src="{avatar_data_uri(key, tier, width)}" {size} alt="{alt}">'
    load = ' loading="lazy"' if lazy else ""
    base = f"{STATIC_URL}/{key}_{tier}"
    return (f'<span class="av {cls}" tabindex="0" title="Touch me!">'
            f'<img class="idle" src="{base}.webp" {size} alt="{alt}"{load}>'
            f'<img class="hov" src="{base}_hover.webp" {size} alt=""{load}></span>')
