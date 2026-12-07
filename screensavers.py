#!/usr/bin/env python3
"""
Terminal screensavers for WSL (or any Linux/macOS terminal).

    python3 screensavers.py              open the selection menu
    python3 screensavers.py pipes        run one directly (name or prefix)
    python3 screensavers.py --random     run a random one
    python3 screensavers.py --cycle 30   cycle through all, 30s each
    python3 screensavers.py --list       list the savers
    python3 screensavers.py -a matrix    "real" screensaver mode: any key quits

In a saver: space = pause/resume, . (or s) = single step, n/p = next/previous,
+/- = speed, r = reset, q = back. Life also has g = glider, b = burst, c = clear,
a = colour mode (rainbow cycle / oldest-is-hottest); oldest cells show white.
wireframe: m = cube/tesseract.  sort / automata: a = next algorithm / rule.

Needs only Python 3 (curses is built in on Linux/WSL). 256-colour terminal
recommended (Windows Terminal + WSL works out of the box).
"""
import argparse
import curses
import itertools
import locale
import math
import os
import random
import sys
import time
from collections import Counter, deque

os.environ.setdefault("ESCDELAY", "25")
locale.setlocale(locale.LC_ALL, "")

MIN_H, MIN_W = 8, 30


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
class Colors:
    """Lazy colour-pair allocator with a graceful 8-colour fallback."""

    n256 = False
    cache = {}

    @classmethod
    def setup(cls):
        curses.start_color()
        try:
            curses.use_default_colors()
        except curses.error:
            pass
        cls.n256 = curses.COLORS >= 256
        cls.cache = {}

    @staticmethod
    def to8(c):
        if c < 8:  # includes -1 (default)
            return c
        if c < 16:
            return c - 8
        if c < 232:
            c -= 16
            r, g, b = c // 36, (c // 6) % 6, c % 6
            return (1 if r >= 3 else 0) | (2 if g >= 3 else 0) | (4 if b >= 3 else 0)
        return 7 if c >= 244 else 0

    @classmethod
    def pair(cls, fg, bg=-1):
        if not cls.n256:
            fg, bg = cls.to8(fg), cls.to8(bg)
        key = (fg, bg)
        if key not in cls.cache:
            idx = len(cls.cache) + 1
            if idx >= curses.COLOR_PAIRS:
                return 0
            curses.init_pair(idx, fg, bg)
            cls.cache[key] = idx
        return curses.color_pair(cls.cache[key])


def put(scr, y, x, s, attr=0):
    """addstr that clips instead of raising."""
    h, w = scr.getmaxyx()
    if y < 0 or y >= h or x >= w:
        return
    if x < 0:
        s = s[-x:]
        x = 0
    if x + len(s) > w:
        s = s[: w - x]
    if not s:
        return
    try:
        scr.addstr(y, x, s, attr)
    except curses.error:
        pass  # bottom-right cell quirk


class Saver:
    name = "?"
    desc = ""
    fps = 30

    def __init__(self, scr):
        self.scr = scr
        self.resize()

    def resize(self):
        self.h, self.w = self.scr.getmaxyx()
        self.reset()

    def reset(self):
        self.scr.erase()

    def step(self):
        raise NotImplementedError

    def on_key(self, k):
        """Saver-specific keys. Return True if handled."""
        return False

    def status(self):
        """Extra text for the status bar."""
        return ""


DIRS = [(0, 1), (1, 0), (0, -1), (-1, 0)]  # right, down, left, up as (dy, dx)
BRIGHT = [196, 208, 226, 46, 51, 27, 201, 255]


# --------------------------------------------------------------------------
# savers
# --------------------------------------------------------------------------
class Pipes(Saver):
    name = "pipes"
    desc = "Coloured pipes snake and turn across the screen (pipes.sh)"
    fps = 45
    TURN = {(0, 1): "┓", (0, 3): "┛", (2, 1): "┏", (2, 3): "┗",
            (1, 0): "┗", (1, 2): "┛", (3, 0): "┏", (3, 2): "┓"}

    def reset(self):
        self.scr.erase()
        self.pipes = [self.spawn() for _ in range(3)]
        self.steps = 0

    def spawn(self):
        return dict(y=random.randrange(self.h), x=random.randrange(self.w),
                    d=random.randrange(4), c=random.choice(BRIGHT),
                    life=random.randint(150, 500))

    def step(self):
        for i, p in enumerate(self.pipes):
            d = p["d"]
            nd = d
            if random.random() < 0.1:
                nd = (d + random.choice((1, 3))) % 4
            ch = "━┃"[d % 2] if nd == d else self.TURN[(d, nd)]
            put(self.scr, p["y"], p["x"], ch, Colors.pair(p["c"]) | curses.A_BOLD)
            dy, dx = DIRS[nd]
            p["y"] = (p["y"] + dy) % self.h
            p["x"] = (p["x"] + dx) % self.w
            p["d"] = nd
            p["life"] -= 1
            if p["life"] <= 0:
                self.pipes[i] = self.spawn()
        self.steps += 1
        if self.steps > self.h * self.w * 1.2:
            self.scr.erase()
            self.steps = 0


class Matrix(Saver):
    name = "matrix"
    desc = "Falling green digital rain"
    fps = 24
    GLYPHS = "ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜﾝ0123456789"
    RAMP = [22, 28, 34, 40, 46, 82]

    def reset(self):
        self.scr.erase()
        self.grid = [[random.choice(self.GLYPHS) for _ in range(self.w)]
                     for _ in range(self.h)]
        self.drops = []
        for _ in range(max(1, self.w // 3)):
            self.spawn(True)

    def spawn(self, anywhere=False):
        n = min(random.randint(6, max(7, self.h)), 40)
        y = random.uniform(-n, self.h) if anywhere else random.uniform(-n, 0)
        self.drops.append(dict(x=random.randrange(self.w), y=y,
                               v=random.uniform(0.4, 1.2), n=n, tail=int(y) - n))

    def step(self):
        h, w, grid, scr = self.h, self.w, self.grid, self.scr
        for _ in range(max(1, w // 20)):
            grid[random.randrange(h)][random.randrange(w)] = random.choice(self.GLYPHS)
        if len(self.drops) < w * 1.5 and random.random() < w / 50:
            self.spawn()
        top = len(self.RAMP) - 1
        for d in self.drops[:]:
            d["y"] += d["v"]
            head, x, n = int(d["y"]), d["x"], d["n"]
            for k in range(n):
                r = head - k
                if 0 <= r < h:
                    if k == 0:
                        attr = Colors.pair(231) | curses.A_BOLD
                    else:
                        attr = Colors.pair(self.RAMP[int((1 - k / n) * top)])
                    put(scr, r, x, grid[r][x], attr)
            new_tail = head - n
            for r in range(d["tail"], new_tail + 1):
                if 0 <= r < h:
                    put(scr, r, x, " ")
            d["tail"] = new_tail + 1
            if new_tail >= h:
                self.drops.remove(d)


class Starfield(Saver):
    name = "starfield"
    desc = "Warp-speed flight through a star field"
    fps = 30

    def reset(self):
        self.scr.erase()
        self.stars = [self.new(True) for _ in range(max(80, self.w * self.h // 18))]

    def new(self, anywhere=False):
        return [random.uniform(-1, 1), random.uniform(-1, 1),
                random.uniform(0.05, 1.0) if anywhere else 1.0]

    def step(self):
        self.scr.erase()
        cx, cy = self.w / 2, self.h / 2
        for i, s in enumerate(self.stars):
            s[2] -= 0.015
            if s[2] <= 0.03:
                self.stars[i] = self.new()
                continue
            x = int(cx + s[0] / s[2] * cx * 0.45)
            y = int(cy + s[1] / s[2] * cy * 0.45)
            if not (0 <= x < self.w and 0 <= y < self.h):
                self.stars[i] = self.new()
                continue
            z = s[2]
            if z > 0.66:
                ch, c, b = ".", 244, 0
            elif z > 0.4:
                ch, c, b = "+", 250, 0
            elif z > 0.2:
                ch, c, b = "*", 255, curses.A_BOLD
            else:
                ch, c, b = "@", 231, curses.A_BOLD
            put(self.scr, y, x, ch, Colors.pair(c) | b)


class Fire(Saver):
    name = "fire"
    desc = "Doom-style rolling flames"
    fps = 30
    PAL = [16, 52, 88, 124, 160, 196, 202, 208, 214, 220, 226, 228, 231]

    def reset(self):
        self.scr.erase()
        self.buf = [[0] * self.w for _ in range(self.h)]
        self.prev = [[0] * self.w for _ in range(self.h)]
        self.attrs = [0] + [Colors.pair(16, c) for c in self.PAL[1:]]

    def step(self):
        h, w, buf = self.h, self.w, self.buf
        top = len(self.PAL) - 1
        buf[h - 1] = [random.randint(top - 3, top) for _ in range(w)]
        for y in range(h - 2, -1, -1):
            row = [0] * w
            below = buf[y + 1]
            for x in range(w):
                src = below[x]
                if src:
                    r = random.randint(0, 3)
                    dst = x - r + 1
                    if 0 <= dst < w:
                        v = src - (r & 1)
                        if v > row[dst]:
                            row[dst] = v
            buf[y] = row
        for y in range(h):
            prow, row = self.prev[y], buf[y]
            for x in range(w):
                v = row[x]
                if v != prow[x]:
                    prow[x] = v
                    put(self.scr, y, x, " ", self.attrs[v])


class Pane:
    """A boxed region used by the hollywood saver."""

    rate = 1

    def __init__(self, scr, title, y, x, h, w, color):
        self.scr, self.title = scr, title
        self.y, self.x, self.h, self.w, self.color = y, x, h, w, color
        self.iy, self.ix, self.ih, self.iw = y + 1, x + 1, h - 2, w - 2
        self.ok = self.ih >= 1 and self.iw >= 8
        self.n = 0
        self.setup()

    def setup(self):
        pass

    def frame(self):
        if self.h < 3 or self.w < 8:
            return
        a = Colors.pair(self.color)
        t = f"─ {self.title} "[: self.w - 2]
        put(self.scr, self.y, self.x, "┌" + t + "─" * (self.w - 2 - len(t)) + "┐", a)
        for r in range(1, self.h - 1):
            put(self.scr, self.y + r, self.x, "│", a)
            put(self.scr, self.y + r, self.x + self.w - 1, "│", a)
        put(self.scr, self.y + self.h - 1, self.x, "└" + "─" * (self.w - 2) + "┘", a)

    def tick(self):
        if not self.ok:
            return
        self.n += 1
        if self.n % self.rate == 0:
            self.update()


class LinePane(Pane):
    def setup(self):
        self.lines = deque(maxlen=max(1, self.ih))

    def update(self):
        self.lines.append(self.make())
        for i in range(self.ih):
            if i < len(self.lines):
                text, col, bold = self.lines[i]
                attr = Colors.pair(col) | (curses.A_BOLD if bold else 0)
            else:
                text, attr = "", 0
            put(self.scr, self.iy + i, self.ix, text[: self.iw].ljust(self.iw), attr)


class HexPane(LinePane):
    def setup(self):
        super().setup()
        self.addr = random.randrange(0x10000000, 0x7FFFFFF0, 16)

    def make(self):
        b = [random.randrange(256) for _ in range(16)]
        hx = " ".join(f"{v:02x}" for v in b[:8]) + "  " + " ".join(f"{v:02x}" for v in b[8:])
        asc = "".join(chr(v) if 32 <= v < 127 else "." for v in b)
        text = f"{self.addr:08x}  {hx}  |{asc}|"
        self.addr += 16
        return (text, 46 if random.random() < 0.1 else 34, False)


class LogPane(LinePane):
    rate = 2

    def make(self):
        t = time.strftime("%H:%M:%S")
        host = f"10.{random.randrange(256)}.{random.randrange(256)}.{random.randrange(1, 255)}"
        key = "".join(random.choice("0123456789abcdef") for _ in range(12))
        n = random.randrange(1, 64)
        events = [
            (f"[{t}] connect {host}:{random.choice((22, 80, 443, 3389, 8080))}", 51, False),
            (f"[{t}] handshake ok  key={key}", 46, False),
            (f"[{t}] bypassing firewall node {n:02d}", 226, False),
            (f"[{t}] decrypting block {n}/64 ...", 39, False),
            (f"[{t}] uploading payload -> {host}", 208, False),
            (f"[{t}] ACCESS GRANTED  {host}", 46, True),
            (f"[{t}] ACCESS DENIED   {host}", 196, True),
        ]
        weights = [3, 3, 2, 3, 2, 1, 1]
        return random.choices(events, weights)[0]


class BarsPane(Pane):
    rate = 2
    LABELS = ["CPU0", "CPU1", "CPU2", "MEM", "NET", "DISK", "CRYPT", "SIGINT", "UPLINK"]

    def setup(self):
        self.vals = [random.random() for _ in self.LABELS]

    def update(self):
        rows = min(self.ih, len(self.LABELS))
        barw = max(1, self.iw - 8 - 5)
        for i in range(rows):
            v = min(1.0, max(0.0, self.vals[i] + random.uniform(-0.12, 0.12)))
            self.vals[i] = v
            y = self.iy + i
            put(self.scr, y, self.ix, f"{self.LABELS[i]:<7}", Colors.pair(51))
            f = int(v * barw)
            col = 46 if v < 0.6 else 226 if v < 0.85 else 196
            put(self.scr, y, self.ix + 8, "█" * f, Colors.pair(col))
            put(self.scr, y, self.ix + 8 + f, "░" * (barw - f), Colors.pair(240))
            put(self.scr, y, self.ix + 8 + barw, f" {int(v * 100):3d}%", Colors.pair(255))


class ScopePane(Pane):
    def setup(self):
        self.t = random.uniform(0, 10)
        self.vals = deque([0.0] * max(1, self.iw), maxlen=max(1, self.iw))

    def update(self):
        self.t += 0.25
        t = self.t
        v = 0.5 + 0.28 * math.sin(t) + 0.15 * math.sin(t * 2.7 + 1) + random.uniform(-0.07, 0.07)
        self.vals.append(min(1.0, max(0.0, v)))
        blocks = "▁▂▃▄▅▆▇"
        for r in range(self.ih):
            rb = self.ih - 1 - r
            line = []
            for val in self.vals:
                e = int(val * self.ih * 8) - rb * 8
                line.append(" " if e <= 0 else "█" if e >= 8 else blocks[e - 1])
            put(self.scr, self.iy + r, self.ix, "".join(line), Colors.pair(51))


class Hollywood(Saver):
    name = "hollywood"
    desc = "Fake hacker terminal: hex dumps, logs, graphs, scopes"
    fps = 20

    def reset(self):
        self.scr.erase()
        h, w, s = self.h, self.w, self.scr
        lw, th = w // 2, h // 2
        self.panes = [
            HexPane(s, "MEMORY DUMP", 0, 0, th, lw, 34),
            LogPane(s, "NETWORK TRACE", th, 0, h - th, lw, 39),
            BarsPane(s, "SYSTEM LOAD", 0, lw, th, w - lw, 208),
            ScopePane(s, "SIGNAL ANALYSIS", th, lw, h - th, w - lw, 51),
        ]
        for p in self.panes:
            p.frame()

    def step(self):
        for p in self.panes:
            p.tick()


class Life(Saver):
    name = "life"
    desc = "Conway's Game of Life. Never auto-resets; oldest cells shown white"
    fps = 15
    # smooth rainbow loop: cells keep shifting colour the longer they survive
    PAL = [196, 202, 208, 214, 220, 226, 190, 154, 118, 82, 46, 47, 48, 49, 50,
           51, 45, 39, 33, 27, 21, 57, 93, 129, 165, 201, 200, 199, 198, 197]
    # "rank" mode: cold -> hot, scaled so the oldest living cell is always hottest
    RANK = [21, 27, 33, 39, 45, 51, 50, 49, 48, 47, 46, 82, 118, 154, 190,
            226, 220, 214, 208, 202, 196]
    GLIDER = [(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)]
    mode = "cycle"

    def reset(self):
        self.scr.erase()
        self.maxage, self.n_oldest = 1, 0
        self.gw, self.gh = max(1, self.w // 2), self.h
        self.cells = {(y, x) for y in range(self.gh) for x in range(self.gw)
                      if random.random() < 0.22}
        self.age = {c: 1 for c in self.cells}
        self.gen = 0
        self.draw_all()

    def draw_all(self):
        for (y, x) in self.cells:
            self.draw(y, x)

    def highlight_oldest(self):
        return self.maxage > 1 and self.n_oldest <= max(3, len(self.cells) // 20)

    def draw(self, y, x):
        a = self.age.get((y, x), 1)
        if a == self.maxage and self.highlight_oldest():
            put(self.scr, y, x * 2, "██", Colors.pair(231) | curses.A_BOLD)
            return
        if self.mode == "rank":
            col = self.RANK[int((a - 1) / max(1, self.maxage - 1) * (len(self.RANK) - 1))]
        else:
            col = self.PAL[(a // 3) % len(self.PAL)]
        put(self.scr, y, x * 2, "██", Colors.pair(col))

    def step(self):
        gh, gw, cells = self.gh, self.gw, self.cells
        counts = Counter()
        for (y, x) in cells:
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dy or dx:
                        counts[((y + dy) % gh, (x + dx) % gw)] += 1
        new = {c for c, n in counts.items() if n == 3 or (n == 2 and c in cells)}
        for (y, x) in cells - new:
            put(self.scr, y, x * 2, "  ")
        self.age = {c: self.age.get(c, 0) + 1 for c in new}
        self.cells = new
        self.update_oldest()
        self.draw_all()
        self.gen += 1

    def update_oldest(self):
        if self.age:
            self.maxage = max(self.age.values())
            self.n_oldest = sum(1 for a in self.age.values() if a == self.maxage)
        else:
            self.maxage, self.n_oldest = 1, 0

    def add(self, pts):
        for c in pts:
            self.cells.add(c)
            self.age[c] = 1
            self.draw(*c)

    def on_key(self, k):
        gh, gw = self.gh, self.gw
        if k == ord("g"):  # drop a glider
            y, x = random.randrange(gh), random.randrange(gw)
            self.add({((y + dy) % gh, (x + dx) % gw) for dy, dx in self.GLIDER})
        elif k == ord("b"):  # random burst
            cy, cx = random.randrange(gh), random.randrange(gw)
            self.add({((cy + dy) % gh, (cx + dx) % gw)
                      for dy in range(-5, 6) for dx in range(-8, 9)
                      if random.random() < 0.5})
        elif k == ord("c"):  # clear board
            self.cells, self.age = set(), {}
            self.update_oldest()
            self.scr.erase()
        elif k == ord("a"):  # toggle colour mode
            self.mode = "rank" if self.mode == "cycle" else "cycle"
            self.draw_all()
        else:
            return False
        return True

    def status(self):
        return (f"gen {self.gen} pop {len(self.cells)} oldest {self.maxage}"
                f" ({self.n_oldest}, white) | a colours:{self.mode} g b c")


class DVD(Saver):
    name = "dvd"
    desc = "Bouncing DVD logo. Wait for the perfect corner hit"
    fps = 20
    LOGO = ["╔═══════╗", "║  DVD  ║", "╚═══════╝"]

    def reset(self):
        self.scr.erase()
        self.lw, self.lh = len(self.LOGO[0]), len(self.LOGO)
        self.x = random.uniform(0, max(1, self.w - self.lw))
        self.y = random.uniform(0, max(1, self.h - self.lh))
        self.vx = random.choice((-1.0, 1.0))
        self.vy = random.choice((-0.5, 0.5))
        self.c = random.choice(BRIGHT)
        self.corners = getattr(self, "corners", 0)

    def step(self):
        for i in range(self.lh):
            put(self.scr, int(self.y) + i, int(self.x), " " * self.lw)
        self.x += self.vx
        self.y += self.vy
        maxx, maxy = max(0, self.w - self.lw), max(0, self.h - self.lh)
        hx = hy = False
        if self.x <= 0:
            self.x, self.vx, hx = 0, abs(self.vx), True
        elif self.x >= maxx:
            self.x, self.vx, hx = maxx, -abs(self.vx), True
        if self.y <= 0:
            self.y, self.vy, hy = 0, abs(self.vy), True
        elif self.y >= maxy:
            self.y, self.vy, hy = maxy, -abs(self.vy), True
        if hx or hy:
            self.c = random.choice([c for c in BRIGHT if c != self.c])
        if hx and hy:
            self.corners += 1
        attr = Colors.pair(self.c) | curses.A_BOLD
        for i, line in enumerate(self.LOGO):
            put(self.scr, int(self.y) + i, int(self.x), line, attr)
        put(self.scr, 0, 1, f"corner hits: {self.corners}", Colors.pair(244))


class Snow(Saver):
    name = "snow"
    desc = "Gentle drifting snowfall"
    fps = 20

    def reset(self):
        self.scr.erase()
        self.t = 0.0
        self.flakes = [self.new(True) for _ in range(max(30, self.w * self.h // 20))]

    def new(self, anywhere=False):
        return dict(x=random.uniform(0, self.w),
                    y=random.uniform(0, self.h) if anywhere else -1.0,
                    v=random.uniform(0.15, 0.7), ph=random.uniform(0, 6.28))

    def step(self):
        self.scr.erase()
        self.t += 0.05
        for i, f in enumerate(self.flakes):
            f["y"] += f["v"]
            f["x"] = (f["x"] + math.sin(self.t + f["ph"]) * 0.25 + 0.05) % self.w
            if f["y"] >= self.h:
                self.flakes[i] = self.new()
                continue
            v = f["v"]
            ch, c = (".", 247) if v < 0.3 else ("+", 252) if v < 0.5 else ("*", 231)
            put(self.scr, int(f["y"]), int(f["x"]), ch, Colors.pair(c))


class Plasma(Saver):
    name = "plasma"
    desc = "Shifting rainbow plasma field"
    fps = 20
    PAL = [196, 202, 208, 214, 220, 226, 190, 154, 118, 82, 46, 47, 48, 49, 50,
           51, 45, 39, 33, 27, 21, 57, 93, 129, 165, 201, 200, 199, 198, 197]

    def reset(self):
        self.scr.erase()
        self.t = 0.0
        self.prev = [[-1] * self.w for _ in range(self.h)]
        self.attrs = [Colors.pair(16, c) for c in self.PAL]

    def step(self):
        self.t += 0.07
        t, n = self.t, len(self.PAL)
        cx, cy = self.w / 2, self.h / 2
        sin, hypot = math.sin, math.hypot
        for y in range(self.h):
            sy = sin(y / 5.0 + t * 0.7)
            prow = self.prev[y]
            for x in range(self.w):
                v = (sin(x / 8.0 + t) + sy + sin((x + y) / 9.0 + t * 0.5)
                     + sin(hypot((x - cx) / 2.0, y - cy) / 4.0 - t))
                i = min(n - 1, max(0, int((v + 4) / 8 * n)))
                if i != prow[x]:
                    prow[x] = i
                    put(self.scr, y, x, " ", self.attrs[i])

RAINBOW = [196, 202, 208, 214, 220, 226, 190, 154, 118, 82, 46, 47, 48, 49, 50,
           51, 45, 39, 33, 27, 21, 57, 93, 129, 165, 201, 200, 199, 198, 197]

FONT = {
    "0": ["███", "█ █", "█ █", "█ █", "███"],
    "1": [" █ ", "██ ", " █ ", " █ ", "███"],
    "2": ["███", "  █", "███", "█  ", "███"],
    "3": ["███", "  █", "███", "  █", "███"],
    "4": ["█ █", "█ █", "███", "  █", "  █"],
    "5": ["███", "█  ", "███", "  █", "███"],
    "6": ["███", "█  ", "███", "█ █", "███"],
    "7": ["███", "  █", "  █", "  █", "  █"],
    "8": ["███", "█ █", "███", "█ █", "███"],
    "9": ["███", "█ █", "███", "  █", "███"],
    ":": [" ", "█", " ", "█", " "],
}


class Clock(Saver):
    name = "clock"
    desc = "Big digital clock that drifts around the screen"
    fps = 10

    def reset(self):
        self.scr.erase()
        self.x, self.y = random.uniform(0, 10), random.uniform(0, 5)
        self.vx, self.vy = 0.4, 0.15

    def step(self):
        scale = 2 if self.w >= 62 else 1
        rows = [""] * 5
        for ch in time.strftime("%H:%M:%S"):
            g = FONT[ch]
            for r in range(5):
                rows[r] += "".join(c * scale for c in g[r]) + " " * scale
        cw = len(rows[0])
        self.scr.erase()
        self.x += self.vx
        self.y += self.vy
        maxx, maxy = max(0, self.w - cw), max(0, self.h - 8)
        if self.x <= 0 or self.x >= maxx:
            self.vx = -self.vx
            self.x = min(max(self.x, 0), maxx)
        if self.y <= 0 or self.y >= maxy:
            self.vy = -self.vy
            self.y = min(max(self.y, 0), maxy)
        col = RAINBOW[int(time.time() / 3) % len(RAINBOW)]
        attr = Colors.pair(col) | curses.A_BOLD
        for r, line in enumerate(rows):
            put(self.scr, int(self.y) + r, int(self.x), line, attr)
        date = time.strftime("%A %d %B %Y")
        put(self.scr, int(self.y) + 6, int(self.x) + max(0, (cw - len(date)) // 2),
            date, Colors.pair(250))


class Aquarium(Saver):
    name = "aquarium"
    desc = "Fish, rising bubbles and swaying seaweed"
    fps = 15
    RIGHT = ["><>", "><(((°>", "}><>", "><))))°>"]
    LEFT = ["<><", "<°)))><", "<><{", "<°((((><"]
    COLS = [208, 214, 51, 201, 226, 46, 196, 39]

    def reset(self):
        self.scr.erase()
        self.t = 0.0
        self.fish = [self.new_fish(True) for _ in range(max(4, self.w // 12))]
        self.bubbles = []
        self.weeds = [(random.randrange(self.w), random.randint(4, 9))
                      for _ in range(max(2, self.w // 10))]

    def new_fish(self, anywhere=False):
        right = random.random() < 0.5
        a = random.randrange(len(self.RIGHT))
        art = (self.RIGHT if right else self.LEFT)[a]
        x = random.uniform(0, self.w) if anywhere else (-len(art) if right else self.w)
        v = random.uniform(0.2, 0.7) * (1 if right else -1)
        return dict(x=x, y=random.randint(1, max(1, self.h - 4)), v=v, art=art,
                    c=random.choice(self.COLS))

    def step(self):
        self.scr.erase()
        self.t += 0.15
        h, w = self.h, self.w
        for x, hgt in self.weeds:
            for j in range(hgt):
                dx = int(round(math.sin(self.t + j * 0.5 + x)))
                put(self.scr, h - 2 - j, x + dx, "()"[j % 2], Colors.pair(28 + (j % 2) * 6))
        put(self.scr, h - 1, 0, "▒" * (w - 1), Colors.pair(94))
        for i, f in enumerate(self.fish):
            f["x"] += f["v"]
            if f["x"] > w or f["x"] < -12:
                self.fish[i] = self.new_fish()
                continue
            if random.random() < 0.02:
                self.bubbles.append(dict(x=f["x"], y=f["y"], v=random.uniform(0.15, 0.4)))
            put(self.scr, f["y"], int(f["x"]), f["art"], Colors.pair(f["c"]) | curses.A_BOLD)
        if random.random() < 0.1:
            self.bubbles.append(dict(x=random.uniform(0, w), y=h - 2, v=random.uniform(0.15, 0.4)))
        for b in self.bubbles[:]:
            b["y"] -= b["v"]
            b["x"] += math.sin(self.t * 2 + b["y"]) * 0.1
            if b["y"] < 0:
                self.bubbles.remove(b)
                continue
            put(self.scr, int(b["y"]), int(b["x"]), "o" if b["v"] > 0.3 else ".", Colors.pair(117))


class Fireworks(Saver):
    name = "fireworks"
    desc = "Rockets burst into falling sparks"
    fps = 25

    def reset(self):
        self.scr.erase()
        self.rockets, self.parts = [], []

    def explode(self, x, y, c):
        n = random.randint(30, 60)
        sp = random.uniform(0.5, 1.1)
        c2 = random.choice(BRIGHT)
        for i in range(n):
            ang = 2 * math.pi * i / n + random.uniform(-0.1, 0.1)
            s = sp * random.uniform(0.6, 1.0)
            life = random.randint(18, 32)
            self.parts.append(dict(x=x, y=y, vx=math.cos(ang) * s * 2, vy=math.sin(ang) * s,
                                   life=life, max=life, c=c if i % 3 else c2))

    def step(self):
        self.scr.erase()
        if random.random() < 0.07 and len(self.rockets) < 4:
            self.rockets.append(dict(x=random.uniform(self.w * 0.15, self.w * 0.85),
                                     y=self.h - 2.0, vy=-random.uniform(0.7, 1.1),
                                     top=random.uniform(self.h * 0.12, self.h * 0.5),
                                     c=random.choice(BRIGHT)))
        for r in self.rockets[:]:
            r["y"] += r["vy"]
            put(self.scr, int(r["y"]), int(r["x"]), "|", Colors.pair(255) | curses.A_BOLD)
            put(self.scr, int(r["y"]) + 1, int(r["x"]), ".", Colors.pair(244))
            if r["y"] <= r["top"]:
                self.explode(r["x"], r["y"], r["c"])
                self.rockets.remove(r)
        for p in self.parts[:]:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            p["vy"] += 0.04
            p["vx"] *= 0.97
            p["life"] -= 1
            if p["life"] <= 0:
                self.parts.remove(p)
                continue
            f = p["life"] / p["max"]
            ch = "*" if f > 0.6 else "+" if f > 0.3 else "."
            col = p["c"] if f > 0.3 else 240
            put(self.scr, int(p["y"]), int(p["x"]), ch, Colors.pair(col) | (curses.A_BOLD if f > 0.6 else 0))


class Maze(Saver):
    name = "maze"
    desc = "A maze carves itself, then floods and solves itself"
    fps = 40

    def tile(self, ty, tx, s="  ", attr=0):
        put(self.scr, ty, tx * 2, s, attr)

    def reset(self):
        self.scr.erase()
        self.cw = max(2, (self.w - 2) // 4)
        self.chh = max(2, (self.h - 2) // 2)
        self.th, self.tw = 2 * self.chh + 1, 2 * self.cw + 1
        self.open = {(1, 1)}
        self.visited = {(0, 0)}
        self.stack = [(0, 0)]
        self.state, self.hold, self.head = "gen", 0, None
        wall = Colors.pair(238)
        for ty in range(self.th):
            for tx in range(self.tw):
                self.tile(ty, tx, "██", wall)
        self.tile(1, 1)

    def step(self):
        if self.state == "gen":
            self.gen_step()
        elif self.state == "solve":
            self.solve_step()
        elif self.state == "path":
            for _ in range(3):
                if self.pi < len(self.path):
                    self.tile(*self.path[self.pi], "██", Colors.pair(231) | curses.A_BOLD)
                    self.pi += 1
                else:
                    self.state, self.hold = "hold", 80
                    break
        else:
            self.hold -= 1
            if self.hold <= 0:
                self.reset()

    def gen_step(self):
        for _ in range(max(1, self.cw * self.chh // 120)):
            if not self.stack:
                if self.head:
                    self.tile(*self.head)
                self.start_solve()
                return
            cy, cx = self.stack[-1]
            nb = [(cy + dy, cx + dx) for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1))
                  if 0 <= cy + dy < self.chh and 0 <= cx + dx < self.cw
                  and (cy + dy, cx + dx) not in self.visited]
            if nb:
                ny, nx = random.choice(nb)
                self.visited.add((ny, nx))
                self.stack.append((ny, nx))
                for t in ((cy + ny + 1, cx + nx + 1), (2 * ny + 1, 2 * nx + 1)):
                    self.open.add(t)
                    self.tile(*t)
            else:
                self.stack.pop()
        if self.stack:
            if self.head:
                self.tile(*self.head)
            cy, cx = self.stack[-1]
            self.head = (2 * cy + 1, 2 * cx + 1)
            self.tile(*self.head, "██", Colors.pair(46))

    def start_solve(self):
        self.state = "solve"
        self.start, self.goal = (1, 1), (2 * self.chh - 1, 2 * self.cw - 1)
        self.queue = deque([self.start])
        self.dist, self.parent = {self.start: 0}, {}

    def solve_step(self):
        for _ in range(max(2, self.cw * self.chh // 60)):
            if not self.queue:
                self.state, self.hold = "hold", 40
                return
            node = self.queue.popleft()
            col = RAINBOW[(self.dist[node] // 4) % len(RAINBOW)]
            self.tile(*node, "  ", Colors.pair(16, col))
            if node == self.goal:
                path, n = [], node
                while n != self.start:
                    path.append(n)
                    n = self.parent[n]
                path.append(self.start)
                self.path, self.pi, self.state = path[::-1], 0, "path"
                return
            y, x = node
            for nb in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if nb in self.open and nb not in self.dist:
                    self.dist[nb] = self.dist[node] + 1
                    self.parent[nb] = node
                    self.queue.append(nb)


class Ant(Saver):
    name = "ant"
    desc = "Langton's ants: chaos, then a highway"
    fps = 30

    def reset(self):
        self.scr.erase()
        self.gw, self.gh = max(1, self.w // 2), self.h
        self.cells, self.steps = {}, 0
        self.ants = [dict(y=self.gh // 2 + random.randint(-4, 4),
                          x=self.gw // 2 + random.randint(-6, 6),
                          d=random.randrange(4), c=c) for c in (51, 226, 201)]

    def step(self):
        cells, gh, gw = self.cells, self.gh, self.gw
        for _ in range(60):
            for a in self.ants:
                pos = (a["y"], a["x"])
                if pos in cells:
                    del cells[pos]
                    put(self.scr, a["y"], a["x"] * 2, "  ")
                    a["d"] = (a["d"] - 1) % 4
                else:
                    cells[pos] = a["c"]
                    put(self.scr, a["y"], a["x"] * 2, "██", Colors.pair(a["c"]))
                    a["d"] = (a["d"] + 1) % 4
                dy, dx = DIRS[a["d"]]
                a["y"], a["x"] = (a["y"] + dy) % gh, (a["x"] + dx) % gw
        self.steps += 60 * len(self.ants)

    def status(self):
        return f"steps {self.steps}"


class Wireframe(Saver):
    name = "wireframe"
    desc = "Spinning 3D cube / 4D tesseract (press m to switch)"
    fps = 30

    def reset(self):
        self.scr.erase()
        self.dim = getattr(self, "dim", 3)
        self.t = 0.0
        self.verts = list(itertools.product((-1.0, 1.0), repeat=self.dim))
        self.edges = [(i, j) for i in range(len(self.verts)) for j in range(i + 1, len(self.verts))
                      if sum(a != b for a, b in zip(self.verts[i], self.verts[j])) == 1]

    def on_key(self, k):
        if k == ord("m"):
            self.dim = 4 if self.dim == 3 else 3
            self.reset()
            return True
        return False

    @staticmethod
    def rot(v, i, j, a):
        c, s = math.cos(a), math.sin(a)
        v = list(v)
        v[i], v[j] = v[i] * c - v[j] * s, v[i] * s + v[j] * c
        return v

    def step(self):
        self.scr.erase()
        self.t += 0.03
        t = self.t
        planes = [(0, 1, 1.0), (0, 2, 0.7), (1, 2, 0.5)]
        if self.dim == 4:
            planes += [(0, 3, 0.9), (1, 3, 0.6), (2, 3, 0.8)]
        pts = []
        for v in self.verts:
            for i, j, sp in planes:
                v = self.rot(v, i, j, t * sp)
            if self.dim == 4:
                k = 2.0 / (2.5 - v[3])
                v = [v[0] * k, v[1] * k, v[2] * k]
            f = 3.0 / (3.0 - v[2])
            unit = min(self.h, self.w / 2) * 0.28
            pts.append((self.w / 2 + v[0] * f * unit * 2, self.h / 2 + v[1] * f * unit, v[2]))
        for n, (i, j) in enumerate(self.edges):
            (x0, y0, z0), (x1, y1, z1) = pts[i], pts[j]
            z = (z0 + z1) / 2
            ch = "#" if z > 0.3 else "+" if z > -0.5 else "."
            col = RAINBOW[(n * 2 + int(t * 8)) % len(RAINBOW)]
            attr = Colors.pair(col) | (curses.A_BOLD if z > 0.3 else 0)
            steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
            for s_ in range(steps + 1):
                u = s_ / steps
                put(self.scr, int(y0 + (y1 - y0) * u), int(x0 + (x1 - x0) * u), ch, attr)


class Tunnel(Saver):
    name = "tunnel"
    desc = "Flying down an endless checkered tunnel"
    fps = 25

    def reset(self):
        self.scr.erase()
        self.t = 0.0
        cx, cy = self.w / 2, self.h / 2
        self.u, self.v = [], []
        for y in range(self.h):
            ur, vr = [], []
            for x in range(self.w):
                dx, dy = (x - cx) / 2.0, y - cy
                r = math.hypot(dx, dy) + 0.3
                ur.append(math.atan2(dy, dx) / math.pi * 8)
                vr.append(20.0 / r)
            self.u.append(ur)
            self.v.append(vr)
        self.prev = [[-2] * self.w for _ in range(self.h)]
        self.attrs = [Colors.pair(16, c) for c in RAINBOW]
        self.dark = Colors.pair(16, 234)

    def step(self):
        self.t += 0.25
        t, n = self.t, len(RAINBOW)
        for y in range(self.h):
            ur, vr, pr = self.u[y], self.v[y], self.prev[y]
            for x in range(self.w):
                b = int(vr[x] + t * 1.5)
                val = (b // 2) % n if ((int(ur[x] + t * 0.3) ^ b) & 1) else -1
                if val != pr[x]:
                    pr[x] = val
                    put(self.scr, y, x, " ", self.attrs[val] if val >= 0 else self.dark)


def _bubble(a):
    n = len(a)
    for i in range(n):
        for j in range(n - i - 1):
            if a[j] > a[j + 1]:
                a[j], a[j + 1] = a[j + 1], a[j]
            yield (j, j + 1)


def _selection(a):
    n = len(a)
    for i in range(n):
        m = i
        for j in range(i + 1, n):
            if a[j] < a[m]:
                m = j
            yield (i, j, m)
        a[i], a[m] = a[m], a[i]
        yield (i, m)


def _insertion(a):
    for i in range(1, len(a)):
        j = i
        while j > 0 and a[j - 1] > a[j]:
            a[j - 1], a[j] = a[j], a[j - 1]
            yield (j, j - 1)
            j -= 1
        yield (i,)


def _quick(a):
    stack = [(0, len(a) - 1)]
    while stack:
        lo, hi = stack.pop()
        if lo >= hi:
            continue
        p, i = a[hi], lo
        for j in range(lo, hi):
            if a[j] < p:
                a[i], a[j] = a[j], a[i]
                i += 1
            yield (j, hi, i)
        a[i], a[hi] = a[hi], a[i]
        yield (i, hi)
        stack += [(lo, i - 1), (i + 1, hi)]


def _heap(a):
    def sift(root, end):
        while 2 * root + 1 <= end:
            child, sw = 2 * root + 1, root
            if a[sw] < a[child]:
                sw = child
            if child + 1 <= end and a[sw] < a[child + 1]:
                sw = child + 1
            if sw == root:
                return
            a[root], a[sw] = a[sw], a[root]
            yield (root, sw)
            root = sw

    n = len(a)
    for start in range((n - 2) // 2, -1, -1):
        yield from sift(start, n - 1)
    for end in range(n - 1, 0, -1):
        a[0], a[end] = a[end], a[0]
        yield (0, end)
        yield from sift(0, end - 1)


def _shell(a):
    n, gap = len(a), len(a) // 2
    while gap > 0:
        for i in range(gap, n):
            j = i
            while j >= gap and a[j - gap] > a[j]:
                a[j - gap], a[j] = a[j], a[j - gap]
                yield (j, j - gap)
                j -= gap
            yield (i,)
        gap //= 2


def _merge(a):
    n, width = len(a), 1
    while width < n:
        for lo in range(0, n, 2 * width):
            mid, hi = min(lo + width, n), min(lo + 2 * width, n)
            left, right = a[lo:mid], a[mid:hi]
            i = j = 0
            for k in range(lo, hi):
                if j >= len(right) or (i < len(left) and left[i] <= right[j]):
                    a[k] = left[i]
                    i += 1
                else:
                    a[k] = right[j]
                    j += 1
                yield (k,)
        width *= 2


class Sort(Saver):
    name = "sort"
    desc = "Sorting algorithm visualiser (bubble, quick, heap, merge...)"
    fps = 30
    ALGS = [("bubble sort", _bubble), ("selection sort", _selection),
            ("insertion sort", _insertion), ("quick sort", _quick),
            ("heap sort", _heap), ("shell sort", _shell), ("merge sort", _merge)]

    def reset(self):
        self.scr.erase()
        self.ai = getattr(self, "ai", 0)
        self.start()

    def start(self):
        self.n = max(8, min(100, self.w // 2))
        self.a = list(range(1, self.n + 1))
        random.shuffle(self.a)
        name, fn = self.ALGS[self.ai % len(self.ALGS)]
        self.title, self.gen = name, fn(self.a)
        self.hl, self.ops, self.sw, self.state, self.hold = (), 0, 0, "sort", 0

    def on_key(self, k):
        if k == ord("a"):  # skip to the next algorithm
            self.ai += 1
            self.start()
            return True
        return False

    def step(self):
        if self.state == "sort":
            for _ in range(max(1, self.n // 8)):
                try:
                    self.hl = next(self.gen)
                    self.ops += 1
                except StopIteration:
                    self.state, self.hl = "sweep", ()
                    break
        elif self.state == "sweep":
            self.sw += max(1, self.n // 30)
            if self.sw >= self.n:
                self.state, self.hold = "hold", 40
        else:
            self.hold -= 1
            if self.hold <= 0:
                self.ai += 1
                self.start()
        self.draw()

    def draw(self):
        self.scr.erase()
        put(self.scr, 0, 1, f"{self.title}  steps: {self.ops}", Colors.pair(250) | curses.A_BOLD)
        area = max(1, self.h - 3)
        bw = max(1, self.w // self.n)
        for i, v in enumerate(self.a):
            if i in self.hl:
                attr = Colors.pair(231) | curses.A_BOLD
            elif i < self.sw:
                attr = Colors.pair(46)
            else:
                attr = Colors.pair(RAINBOW[v * len(RAINBOW) // (self.n + 1)])
            bh = max(1, v * area // self.n)
            for r in range(bh):
                put(self.scr, self.h - 2 - r, i * bw, "█" * max(1, bw - (1 if bw > 2 else 0)), attr)

    def status(self):
        return "a next algorithm"


class Ripples(Saver):
    name = "ripples"
    desc = "Rain falling on still water"
    fps = 25
    FADE = [255, 51, 45, 39, 33, 27, 24, 238]

    def reset(self):
        self.scr.erase()
        self.drops, self.rips = [], []

    def step(self):
        self.scr.erase()
        h, w = self.h, self.w
        if random.random() < 0.4:
            self.drops.append(dict(x=random.randrange(w), y=0.0, v=random.uniform(0.9, 1.5),
                                   target=random.uniform(h * 0.4, h - 2)))
        for d in self.drops[:]:
            d["y"] += d["v"]
            if d["y"] >= d["target"]:
                self.rips.append(dict(x=d["x"], y=d["target"], r=0.5, mx=random.uniform(6, 14)))
                self.drops.remove(d)
            else:
                put(self.scr, int(d["y"]), d["x"], "│", Colors.pair(67))
        for rp in self.rips[:]:
            rp["r"] += 0.45
            f = rp["r"] / rp["mx"]
            if f > 1:
                self.rips.remove(rp)
                continue
            attr = Colors.pair(self.FADE[int(f * (len(self.FADE) - 1))])
            for radius in (rp["r"], rp["r"] - 2.5):
                if radius < 0.5:
                    continue
                for i in range(int(radius * 8) + 8):
                    ang = 2 * math.pi * i / (int(radius * 8) + 8)
                    put(self.scr, int(rp["y"] + math.sin(ang) * radius * 0.9),
                        int(rp["x"] + math.cos(ang) * radius * 2), "o" if f < 0.3 else ".", attr)


class Boids(Saver):
    name = "boids"
    desc = "Flocking birds: separation, alignment, cohesion"
    fps = 25
    ARROWS = "→↘↓↙←↖↑↗"

    def reset(self):
        self.scr.erase()
        self.W, self.H = self.w / 2.0, float(self.h)  # isotropic units (cells are 2:1)
        n = max(15, min(70, self.w * self.h // 90))
        self.b = [dict(x=random.uniform(0, self.W), y=random.uniform(0, self.H),
                       vx=random.uniform(-1, 1), vy=random.uniform(-1, 1)) for _ in range(n)]

    def step(self):
        self.scr.erase()
        W, H = self.W, self.H
        for a in self.b:
            sx = sy = ax = ay = cx = cy = 0.0
            cnt = 0
            for o in self.b:
                if o is a:
                    continue
                dx, dy = o["x"] - a["x"], o["y"] - a["y"]
                if dx > W / 2: dx -= W
                elif dx < -W / 2: dx += W
                if dy > H / 2: dy -= H
                elif dy < -H / 2: dy += H
                d2 = dx * dx + dy * dy
                if d2 < 36.0:
                    cnt += 1
                    ax += o["vx"]; ay += o["vy"]; cx += dx; cy += dy
                    if 0 < d2 < 6.25:
                        sx -= dx / d2; sy -= dy / d2
            if cnt:
                a["vx"] += (ax / cnt - a["vx"]) * 0.05 + cx / cnt * 0.01 + sx * 0.6
                a["vy"] += (ay / cnt - a["vy"]) * 0.05 + cy / cnt * 0.01 + sy * 0.6
            a["vx"] += random.uniform(-0.06, 0.06)
            a["vy"] += random.uniform(-0.06, 0.06)
            sp = math.hypot(a["vx"], a["vy"]) or 0.01
            tgt = min(1.1, max(0.5, sp))
            a["vx"] *= tgt / sp
            a["vy"] *= tgt / sp
        for a in self.b:
            a["x"] = (a["x"] + a["vx"]) % W
            a["y"] = (a["y"] + a["vy"]) % H
            ang = math.atan2(a["vy"], a["vx"]) % (2 * math.pi)
            ch = self.ARROWS[int(((ang + math.pi / 8) % (2 * math.pi)) / (math.pi / 4))]
            col = RAINBOW[int(ang / (2 * math.pi) * len(RAINBOW)) % len(RAINBOW)]
            put(self.scr, int(a["y"]), int(a["x"] * 2), ch, Colors.pair(col) | curses.A_BOLD)


class Sand(Saver):
    name = "sand"
    desc = "Falling sand piles up, then drains like an hourglass"
    fps = 40

    def reset(self):
        self.scr.erase()
        self.g = [[0] * self.w for _ in range(self.h)]
        self.count, self.hue, self.t, self.draining = 0, 1, 0, False

    def step(self):
        h, w, g = self.h, self.w, self.g
        self.t += 1
        dirty = set()
        if not self.draining:
            ex = int(w / 2 + math.sin(self.t * 0.03) * w * 0.35)
            for _ in range(3):
                x = ex + random.randint(-1, 1)
                if 0 <= x < w and not g[0][x]:
                    g[0][x] = self.hue
                    self.count += 1
                    dirty.add((0, x))
            if self.t % 8 == 0:
                self.hue = self.hue % len(RAINBOW) + 1
            if self.count > w * h * 0.35:
                self.draining = True
        else:
            for x in range(max(0, w // 2 - 2), min(w, w // 2 + 3)):
                if g[h - 1][x]:
                    g[h - 1][x] = 0
                    self.count -= 1
                    dirty.add((h - 1, x))
            if self.count < w * h * 0.03:
                self.draining = False
        for y in range(h - 2, -1, -1):
            row, below = g[y], g[y + 1]
            xs = range(w) if (y + self.t) % 2 else range(w - 1, -1, -1)
            for x in xs:
                v = row[x]
                if not v:
                    continue
                if not below[x]:
                    below[x], row[x] = v, 0
                    dirty.add((y, x)); dirty.add((y + 1, x))
                    continue
                d = random.choice((-1, 1))
                for dx in (d, -d):
                    nx = x + dx
                    if 0 <= nx < w and not below[nx]:
                        below[nx], row[x] = v, 0
                        dirty.add((y, x)); dirty.add((y + 1, nx))
                        break
        for (y, x) in dirty:
            v = g[y][x]
            if v:
                put(self.scr, y, x, "█", Colors.pair(RAINBOW[v - 1]))
            else:
                put(self.scr, y, x, " ")

    def status(self):
        return "draining" if self.draining else f"{self.count} grains"


class DNA(Saver):
    name = "dna"
    desc = "Rotating DNA double helix scrolling past"
    fps = 25
    PAIRS = [("A", "T"), ("T", "A"), ("C", "G"), ("G", "C")]

    def reset(self):
        self.scr.erase()
        self.t, self.scroll = 0.0, 0.0
        self.seq = [random.choice(self.PAIRS) for _ in range(512)]

    def step(self):
        self.scr.erase()
        self.t += 0.12
        self.scroll += 0.35
        cx = self.w / 2
        R = max(3, min(self.w // 3, 16))
        for y in range(self.h):
            idx = int(y + self.scroll)
            ph = (y + self.scroll) * 0.4 + self.t
            sn, cs = math.sin(ph), math.cos(ph)
            x1, x2 = int(cx + sn * R), int(cx - sn * R)
            a, b = self.seq[idx % 512]
            if idx % 2 == 0 and abs(x1 - x2) > 1:
                lo, hi = min(x1, x2), max(x1, x2)
                put(self.scr, y, lo + 1, "·" * (hi - lo - 1), Colors.pair(240))
            for depth, x, letter, col in sorted([(cs, x1, a, 51), (-cs, x2, b, 201)]):
                attr = Colors.pair(col) | (curses.A_BOLD if depth > 0 else 0)
                put(self.scr, y, x, letter if depth > 0 else letter.lower(), attr)


class Mandelbrot(Saver):
    name = "mandelbrot"
    desc = "Zooming deeper into the Mandelbrot set"
    fps = 25
    TARGETS = [(-0.7436447860, 0.1318252536), (-0.1011, 0.9563),
               (-1.7687788, -0.0017389), (-0.7453, 0.1127), (0.2549870, 0.0005)]

    def reset(self):
        self.scr.erase()
        self.attrs = [Colors.pair(16, c) for c in RAINBOW]
        self.target = random.choice(self.TARGETS)
        self.level = 0
        self.begin()

    def begin(self):
        self.scale = 3.0 * 0.78 ** self.level
        self.maxit = 40 + self.level * 6
        self.row, self.hold = 0, 8

    def step(self):
        h, w = self.h, self.w
        if self.row >= h:
            self.hold -= 1
            if self.hold <= 0:
                self.level += 1
                if self.level > 55:
                    self.target = random.choice(self.TARGETS)
                    self.level = 0
                self.begin()
            return
        tx, ty = self.target
        span_r = self.scale * (w / 2.0) / h
        n_col = len(RAINBOW)
        for _ in range(max(1, h // 12)):
            if self.row >= h:
                break
            ci = ty + (self.row / h - 0.5) * self.scale
            for x in range(w):
                c = complex(tx + (x / w - 0.5) * span_r, ci)
                z, n = 0j, 0
                while n < self.maxit and z.real * z.real + z.imag * z.imag <= 4.0:
                    z = z * z + c
                    n += 1
                if n >= self.maxit:
                    put(self.scr, self.row, x, " ")
                else:
                    put(self.scr, self.row, x, " ", self.attrs[(n + self.level * 3) % n_col])
            self.row += 1

    def status(self):
        return f"zoom x{1 / self.scale:,.0f}"


class Skyline(Saver):
    name = "skyline"
    desc = "Night city: stars, moon, flickering windows, shooting stars"
    fps = 12
    MOON = ["  ▄██▄  ", " ██████ ", " ██████ ", "  ▀██▀  "]

    def reset(self):
        self.scr.erase()
        self.t, self.shoot = 0, None
        self.stars = [(random.randrange(self.w), random.randrange(max(1, self.h * 2 // 3)),
                       random.random()) for _ in range(max(10, self.w * self.h // 40))]
        self.buildings, x = [], 0
        while x < self.w:
            bw = random.randint(6, 12)
            bh = random.randint(max(3, self.h // 5), max(4, self.h * 3 // 5))
            wins = {(wy, wx): random.random() < 0.45
                    for wy in range(2, bh - 1, 2) for wx in range(1, bw - 1, 2)}
            self.buildings.append(dict(x=x, bw=bw, bh=bh, wins=wins))
            x += bw + random.randint(0, 1)

    def step(self):
        self.scr.erase()
        self.t += 1
        h, w, t = self.h, self.w, self.t
        for x, y, ph in self.stars:
            v = (math.sin(t * 0.3 + ph * 20) + 1) / 2
            put(self.scr, y, x, "*" if v > 0.6 else ".", Colors.pair(255 if v > 0.6 else 244))
        for i, line in enumerate(self.MOON):
            put(self.scr, 2 + i, max(0, w * 3 // 4), line, Colors.pair(230) | curses.A_BOLD)
        if self.shoot is None and random.random() < 0.03:
            self.shoot = [random.uniform(w * 0.3, w), 1.0, random.choice((-2.0, 2.0)), 0.7]
        if self.shoot:
            s = self.shoot
            for k in range(6):
                put(self.scr, int(s[1] - k * s[3]), int(s[0] - k * s[2]), "-.:"[min(2, k // 2)] if k else "*",
                    Colors.pair(255 - k * 3))
            s[0] += s[2]; s[1] += s[3]
            if s[1] > h * 0.6 or not (0 <= s[0] < w):
                self.shoot = None
        for b in self.buildings:
            top = h - b["bh"]
            for r in range(b["bh"]):
                put(self.scr, top + r, b["x"], "█" * b["bw"], Colors.pair(236 if r else 240))
            for (wy, wx), lit in list(b["wins"].items()):
                if random.random() < 0.004:
                    b["wins"][(wy, wx)] = lit = not lit
                put(self.scr, top + wy, b["x"] + wx, "■",
                    Colors.pair(226) | curses.A_BOLD if lit else Colors.pair(234))


class Lava(Saver):
    name = "lava"
    desc = "Lava-lamp metaballs drifting and merging"
    fps = 20
    PAL = [53, 89, 125, 161, 197, 203, 209, 215, 221, 227]

    def reset(self):
        self.scr.erase()
        self.blobs = [dict(x=random.uniform(0, self.w / 2.0), y=random.uniform(0, self.h),
                           r2=random.uniform(self.h * 0.15, self.h * 0.32) ** 2,
                           vx=random.uniform(-0.25, 0.25), vy=random.uniform(-0.3, 0.3))
                      for _ in range(6)]
        self.prev = [[-2] * self.w for _ in range(self.h)]
        self.attrs = [Colors.pair(16, c) for c in self.PAL]

    def step(self):
        W = self.w / 2.0
        for b in self.blobs:
            b["x"] += b["vx"]; b["y"] += b["vy"]
            if not 0 <= b["x"] <= W: b["vx"] = -b["vx"]
            if not 0 <= b["y"] <= self.h: b["vy"] = -b["vy"]
        bl = [(b["x"], b["y"], b["r2"]) for b in self.blobs]
        top = len(self.PAL) - 1
        for y in range(self.h):
            pr = self.prev[y]
            for x in range(self.w):
                hx = x / 2.0
                f = 0.0
                for bx, by, r2 in bl:
                    dx, dy = hx - bx, y - by
                    f += r2 / (dx * dx + dy * dy + 0.5)
                lvl = -1 if f < 0.5 else min(top, int((f - 0.5) * 3))
                if lvl != pr[x]:
                    pr[x] = lvl
                    put(self.scr, y, x, " ", self.attrs[lvl] if lvl >= 0 else 0)


class Lightning(Saver):
    name = "lightning"
    desc = "Thunderstorm with forking bolts, flashes and rain"
    fps = 20
    BOLT = [231, 231, 250, 247, 244, 240]

    def reset(self):
        self.scr.erase()
        self.bolts, self.flash = [], 0
        self.rain = [[random.uniform(0, self.w + self.h // 2), random.uniform(0, self.h)]
                     for _ in range(max(10, self.w // 3))]
        self.cloud = [int(2 + 1.5 * math.sin(x / 6.0) + 1.2 * math.sin(x / 2.3 + 1)) for x in range(self.w)]

    def make_bolt(self, y, x, length=None, depth=0):
        segs, y0 = [], y
        while y < self.h - 1 and (length is None or y - y0 < length):
            dx = random.choice((-1, 0, 0, 1))
            segs.append((y, x, "/" if dx < 0 else "\\" if dx > 0 else "|"))
            x = max(0, min(self.w - 1, x + dx))
            y += 1
            if depth < 2 and random.random() < 0.07:
                segs += self.make_bolt(y, x, random.randint(3, 10), depth + 1)
        return segs

    def step(self):
        self.scr.erase()
        h, w = self.h, self.w
        if self.flash > 0:
            for y in range(h - 1):
                put(self.scr, y, 0, " " * w, Colors.pair(16, 236))
            self.flash -= 1
        for x in range(w):
            for y in range(self.cloud[x] + 1):
                put(self.scr, y, x, "▒", Colors.pair(240 if y < self.cloud[x] else 238))
        for d in self.rain:
            d[1] += 1.3
            d[0] -= 0.5
            if d[1] >= h or d[0] < 0:
                d[0], d[1] = random.uniform(0, w + h // 2), 0.0
            put(self.scr, int(d[1]), int(d[0]), "/", Colors.pair(67))
        if random.random() < 0.03:
            x = random.randrange(w)
            self.bolts.append(dict(segs=self.make_bolt(self.cloud[x] + 1, x), age=0))
            self.flash = 2
        for b in self.bolts[:]:
            idx = b["age"]
            if idx >= len(self.BOLT):
                self.bolts.remove(b)
                continue
            attr = Colors.pair(self.BOLT[idx]) | (curses.A_BOLD if idx < 2 else 0)
            for (y, x, ch) in b["segs"]:
                put(self.scr, y, x, ch, attr)
            b["age"] += 1


class Spiro(Saver):
    name = "spiro"
    desc = "Spirograph curves drawn in rainbow ink"
    fps = 30

    def reset(self):
        self.new()

    def new(self):
        self.scr.erase()
        self.R = random.randint(5, 13)
        self.r = random.randint(2, self.R - 1)
        self.d = random.uniform(self.r * 0.6, self.r * 1.6)
        self.t, self.hold = 0.0, 0
        self.period = 2 * math.pi * self.r / math.gcd(self.R, self.r)
        ext = (self.R - self.r) + self.d
        self.sc = min(self.w / 4.0, self.h / 2.0) * 0.92 / ext

    def step(self):
        if self.t >= self.period:
            self.hold += 1
            if self.hold > 70:
                self.new()
            return
        k = (self.R - self.r) / self.r
        for _ in range(8):
            self.t += 0.03
            x = (self.R - self.r) * math.cos(self.t) + self.d * math.cos(k * self.t)
            y = (self.R - self.r) * math.sin(self.t) - self.d * math.sin(k * self.t)
            col = RAINBOW[int(self.t * 6) % len(RAINBOW)]
            put(self.scr, int(self.h / 2 + y * self.sc), int(self.w / 2 + x * self.sc * 2),
                "*", Colors.pair(col) | curses.A_BOLD)

    def status(self):
        return f"R={self.R} r={self.r} d={self.d:.1f}"


class Automata(Saver):
    name = "automata"
    desc = "1D cellular automata (rule 30, 90, 110...) scrolling down"
    fps = 30
    RULES = [30, 90, 110, 45, 54, 150, 182, 126, 22, 73]

    def reset(self):
        self.scr.erase()
        self.ri = getattr(self, "ri", 0)
        self.start()

    def start(self):
        self.rule = self.RULES[self.ri % len(self.RULES)]
        row = [0] * self.w
        if self.rule in (110, 54, 73, 22):
            row = [random.randint(0, 1) for _ in range(self.w)]
        else:
            row[self.w // 2] = 1
        self.rows = deque([row], maxlen=self.h)
        self.count, self.hue = 0, random.randrange(len(RAINBOW))

    def on_key(self, k):
        if k == ord("a"):
            self.ri += 1
            self.scr.erase()
            self.start()
            return True
        return False

    def step(self):
        for _ in range(2):
            row, n, r = self.rows[-1], self.w, self.rule
            self.rows.append([(r >> (4 * row[i - 1] + 2 * row[i] + row[(i + 1) % n])) & 1
                              for i in range(n)])
            self.count += 1
        if self.count > self.h * 5:
            self.ri += 1
            self.scr.erase()
            self.start()
        n_col = len(RAINBOW)
        for i, row in enumerate(self.rows):
            put(self.scr, i, 0, "".join("█" if c else " " for c in row),
                Colors.pair(RAINBOW[(self.hue + i) % n_col]))

    def status(self):
        return f"rule {self.rule} | a next rule"


SAVERS = [Pipes, Matrix, Starfield, Fire, Hollywood, Life, DVD, Snow, Plasma,
          Clock, Aquarium, Fireworks, Maze, Ant, Wireframe, Tunnel, Sort, Ripples,
          Boids, Sand, DNA, Mandelbrot, Skyline, Lava, Lightning, Spiro, Automata]


# --------------------------------------------------------------------------
# menu + player
# --------------------------------------------------------------------------
def menu(stdscr, idx):
    n = len(SAVERS)
    stdscr.keypad(True)
    stdscr.timeout(-1)
    while True:
        stdscr.erase()
        h, w = stdscr.getmaxyx()
        title = "T E R M I N A L   S C R E E N S A V E R S"
        tx = max(0, (w - len(title)) // 2)
        put(stdscr, 1, tx, title, Colors.pair(46) | curses.A_BOLD)
        put(stdscr, 2, tx, "─" * len(title), Colors.pair(22))
        vis = max(1, h - 9)
        first = max(0, min(idx - vis // 2, n - vis))
        for row, i in enumerate(range(first, min(n, first + vis))):
            cls = SAVERS[i]
            label = f" {i + 1:>2}  {cls.name:<10} {cls.desc}"
            if i == idx:
                attr = curses.A_REVERSE | Colors.pair(51)
            else:
                attr = Colors.pair(250)
            put(stdscr, 4 + row, 2, label.ljust(max(0, w - 4))[: max(0, w - 4)], attr)
        if first > 0:
            put(stdscr, 3, 2, "  ▲ more", Colors.pair(244))
        if first + vis < n:
            put(stdscr, 4 + vis, 2, "  ▼ more", Colors.pair(244))
        foot = ["↑/↓ select   Enter play   1-9 play first nine   PgUp/PgDn jump",
                "r random   c cycle all (20s each)   q quit",
                "in a saver: space pause  . step  n/p switch  +/- speed  r reset  q back"]
        for j, line in enumerate(foot):
            put(stdscr, h - 3 + j, 2, line, Colors.pair(244))
        stdscr.refresh()
        k = stdscr.getch()
        if k in (curses.KEY_UP, ord("k")):
            idx = (idx - 1) % n
        elif k in (curses.KEY_DOWN, ord("j")):
            idx = (idx + 1) % n
        elif k == curses.KEY_HOME:
            idx = 0
        elif k == curses.KEY_END:
            idx = n - 1
        elif k == curses.KEY_PPAGE:
            idx = max(0, idx - 5)
        elif k == curses.KEY_NPAGE:
            idx = min(n - 1, idx + 5)
        elif k in (10, 13, curses.KEY_ENTER):
            return ("play", idx)
        elif ord("1") <= k <= ord("9") and k - ord("1") < n:
            return ("play", k - ord("1"))
        elif k == ord("r"):
            return ("play", random.randrange(n))
        elif k in (ord("c"), ord("a")):
            return ("cycle", idx)
        elif k in (ord("q"), 27):
            return ("quit", idx)


def play(stdscr, idx, cycle, direct, any_key):
    """Run savers until the user leaves. Returns (result, idx)."""
    n = len(SAVERS)
    stdscr.keypad(True)
    curses.curs_set(0)
    saver = SAVERS[idx](stdscr)
    speed = 1.0
    paused = False
    step_once = False
    now = time.monotonic()
    banner_until = now + 3.0
    banner_on = False
    switch_at = now + cycle if cycle else None

    def load(i):
        stdscr.erase()
        stdscr.touchwin()
        return SAVERS[i](stdscr)

    while True:
        t0 = time.monotonic()
        h, w = stdscr.getmaxyx()
        if h >= MIN_H and w >= MIN_W:
            if not paused or step_once:
                saver.step()
                step_once = False
        else:
            stdscr.erase()
            put(stdscr, 0, 0, "terminal too small")

        win = None
        if (t0 < banner_until or paused) and h >= 2:
            win = curses.newwin(1, w, h - 1, 0)
            extra = saver.status()
            text = (f" {'[PAUSED] ' if paused else ''}{saver.name} {idx + 1}/{n}"
                    f" | {speed:.2f}x | space pause . step n/p switch +/- speed"
                    f" r reset q {'quit' if direct else 'menu'}"
                    f"{' | ' + extra if extra else ''} ")
            try:
                win.addstr(0, 0, text.ljust(w - 1)[: w - 1], curses.A_REVERSE)
            except curses.error:
                pass
            banner_on = True
        elif banner_on:
            stdscr.touchwin()
            banner_on = False

        stdscr.noutrefresh()
        if win is not None:
            win.touchwin()
            win.noutrefresh()
        curses.doupdate()

        wait = max(0.0, 1.0 / (saver.fps * speed) - (time.monotonic() - t0))
        stdscr.timeout(int(wait * 1000))
        keys = []
        k = stdscr.getch()
        stdscr.timeout(0)
        while k != -1:
            keys.append(k)
            k = stdscr.getch()

        changed = resized = False
        for k in keys:
            if k == curses.KEY_RESIZE:
                resized = True
                continue
            if any_key:
                return ("quit", idx)
            if k in (ord("q"), 27):
                return ("quit" if direct else "menu", idx)
            elif k == ord(" "):
                paused = not paused
            elif k in (ord("."), ord("s")):
                paused = True
                step_once = True
            elif saver.on_key(k):
                pass
            elif k in (ord("n"), curses.KEY_RIGHT):
                idx = (idx + 1) % n
                changed = True
            elif k in (ord("p"), curses.KEY_LEFT):
                idx = (idx - 1) % n
                changed = True
            elif k in (ord("+"), ord("=")):
                speed = min(4.0, speed * 1.25)
            elif k in (ord("-"), ord("_")):
                speed = max(0.25, speed / 1.25)
            elif k == ord("r"):
                changed = True
            banner_until = time.monotonic() + 3.0

        if paused and cycle:
            switch_at = time.monotonic() + cycle
        if switch_at and time.monotonic() >= switch_at:
            idx = (idx + 1) % n
            changed = True
            switch_at = time.monotonic() + cycle
        if changed:
            saver = load(idx)
            paused = False
        elif resized:
            saver.resize()
            stdscr.touchwin()


def find_saver(name):
    hits = [i for i, c in enumerate(SAVERS) if c.name.startswith(name.lower())]
    exact = [i for i in hits if SAVERS[i].name == name.lower()]
    return (exact or hits or [None])[0]


def app(stdscr, args):
    curses.curs_set(0)
    Colors.setup()
    stdscr.keypad(True)
    n = len(SAVERS)
    idx, direct, cycle = 0, False, 0
    if args.name is not None:
        idx, direct = args.name, True
    elif args.random:
        idx, direct = random.randrange(n), True
    if args.cycle:
        cycle, direct = args.cycle, True
    while True:
        if not direct:
            act = menu(stdscr, idx)
            idx = act[1]
            if act[0] == "quit":
                return
            cycle = 20 if act[0] == "cycle" else 0
        res, idx = play(stdscr, idx, cycle, direct, args.any_key)
        if res == "quit":
            return


def main():
    ap = argparse.ArgumentParser(description="Terminal screensaver collection")
    ap.add_argument("name", nargs="?", help="saver to run (name or prefix)")
    ap.add_argument("-l", "--list", action="store_true", help="list savers and exit")
    ap.add_argument("-r", "--random", action="store_true", help="run a random saver")
    ap.add_argument("-c", "--cycle", nargs="?", const=20, default=0, type=int,
                    metavar="SECS", help="cycle through all savers (default 20s each)")
    ap.add_argument("-a", "--any-key", action="store_true",
                    help="any key quits (classic screensaver behaviour)")
    args = ap.parse_args()

    if args.list:
        for c in SAVERS:
            print(f"{c.name:<10} {c.desc}")
        return
    if args.name:
        i = find_saver(args.name)
        if i is None:
            print(f"unknown saver '{args.name}'. Try --list.", file=sys.stderr)
            sys.exit(2)
        args.name = i
    else:
        args.name = None
    try:
        curses.wrapper(app, args)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
