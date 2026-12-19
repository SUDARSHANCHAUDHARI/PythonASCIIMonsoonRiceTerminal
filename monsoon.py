#!/usr/bin/env python3
"""ASCII monsoon rice terraces in the terminal.

Terminal twin of ThreeJSASCIIMonsoonRice: the storm below is a port of the three.js page's
simulation (same seed, same layout, same physics). Standard library only.
"""
import argparse
import math
import os
import select
import shutil
import signal
import sys
import time

# ---------- simulation (shared with the three.js page) ----------
# Positions are fractions of the screen height (x is divided by the aspect to stay round).
SEED = 2028
HORIZON = 0.42            # where the hills meet the first terrace
NT = 6                    # number of terraces
DROPS = 340               # raindrops in heavy rain
DROPS_LIGHT = 90          # raindrops in light rain
RAIN_VY = 1.15            # screen heights per second
RAIN_VX = 0.14            # wind slant
MAX_RIPPLES = 48
RIPPLE_S = 1.1
PALMS = [
    {'x': 0.1, 'y': 0.7, 'h': 0.34, 'lean': -0.05, 'ph': 0.4},
    {'x': 0.16, 'y': 0.75, 'h': 0.27, 'lean': 0.04, 'ph': 2.1},
    {'x': 0.91, 'y': 0.6, 'h': 0.23, 'lean': -0.03, 'ph': 4.0},
]
SALA = {'x': 0.74, 'y': 0.66}
RAMP = ' .,:-~=+*vxo%#&W@'
M32 = 0xFFFFFFFF


def imul(a, b):
    return (a * b) & M32


def jround(v):
    # JavaScript Math.round: halves go up.
    return math.floor(v + 0.5)


def mulberry32(seed):
    state = [seed & M32]

    def rnd():
        state[0] = (state[0] + 0x6D2B79F5) & M32
        t = state[0]
        t = imul(t ^ (t >> 15), 1 | t)
        t = ((t + imul(t ^ (t >> 7), 61 | t)) & M32) ^ t
        return ((t ^ (t >> 14)) & M32) / 4294967296
    return rnd


def make_scene():
    r = mulberry32(SEED)
    clouds = []
    for _ in range(7):
        puffs = []
        for j in range(6):
            puffs.append({'dx': (j - 2.5) * 0.09 + (r() - 0.5) * 0.04, 'dy': (r() - 0.5) * 0.03,
                          'rx': 0.07 + r() * 0.06, 'ry': 0.035 + r() * 0.03})
        clouds.append({'x': r() * 1.4 - 0.2, 'y': 0.05 + r() * 0.2, 'sc': 0.9 + r() * 0.6,
                       'sp': 0.006 + r() * 0.014, 'puffs': puffs})
    hills = [
        {'base': HORIZON - 0.07, 'a1': 0.035, 'f1': 5 + r() * 2, 'p1': r() * 6.283, 'a2': 0.015,
         'f2': 13 + r() * 4, 'p2': r() * 6.283, 'c': (70, 104, 112)},
        {'base': HORIZON - 0.02, 'a1': 0.03, 'f1': 3 + r() * 2, 'p1': r() * 6.283, 'a2': 0.012,
         'f2': 11 + r() * 4, 'p2': r() * 6.283, 'c': (44, 110, 72)},
    ]
    terraces = []
    for i in range(NT):
        k = i / NT
        tufts = []
        for _ in range(30 + i * 16):
            tufts.append({'x': r(), 'd': r(), 'ph': r() * 6.283})
        terraces.append({'y0': HORIZON + 0.02 + (1 - HORIZON - 0.02) * k ** 1.5, 'amp': 0.004 + 0.016 * k,
                         'fr': 4 + r() * 5, 'ph': r() * 6.283, 'tufts': tufts})
    drops = []
    for _ in range(DROPS):
        drops.append({'x': r() * 1.3 - 0.2, 'y': r() * 1.1, 'g': HORIZON + 0.04 + r() * (0.96 - HORIZON),
                      's': 0.8 + r() * 0.4})
    return {'r': r, 'clouds': clouds, 'hills': hills, 'terraces': terraces, 'drops': drops, 'ripples': [],
            'bolt': None, 'heavy': True, 'flash': 0.0, 'next_bolt': 3.5, 'strikes': 0}


def strike(sc, cx=None):
    # A lightning bolt from the cloud base down into the paddies, with one fork.
    r = sc['r']
    rx = 0.15 + r() * 0.7
    x = rx if cx is None else cx
    y_end = HORIZON + 0.02 + r() * 0.1
    n = 14
    pts = []
    for i in range(n + 1):
        pts.append((x, 0.1 + ((y_end - 0.1) * i) / n))
        x += (r() - 0.5) * 0.05
    d = -1 if r() < 0.5 else 1
    fork = []
    for i in range(1, 6):
        fork.append((pts[6][0] + d * i * 0.02 + (r() - 0.5) * 0.02, pts[6][1] + i * 0.025))
    sc['bolt'] = {'pts': pts, 'fork': fork, 'life': 0.35, 'again': True}
    sc['flash'] = 1.0
    sc['strikes'] += 1


def step_scene(sc, dt, aspect):
    r = sc['r']
    sc['flash'] = max(0.0, sc['flash'] - dt * 3)
    sc['next_bolt'] -= dt
    if sc['next_bolt'] <= 0:
        strike(sc)
        sc['next_bolt'] = 5 + r() * 7 if sc['heavy'] else 11 + r() * 14
    if sc['bolt']:
        sc['bolt']['life'] -= dt
        if sc['bolt']['again'] and sc['bolt']['life'] < 0.22:
            sc['flash'] = max(sc['flash'], 0.7)
            sc['bolt']['again'] = False
        if sc['bolt']['life'] <= 0:
            sc['bolt'] = None
    for c in sc['clouds']:
        c['x'] += (c['sp'] * dt) / aspect
        if c['x'] > 1.3:
            c['x'] = -0.3
    n = DROPS if sc['heavy'] else DROPS_LIGHT
    for i in range(n):
        d = sc['drops'][i]
        d['y'] += RAIN_VY * d['s'] * dt
        d['x'] += (RAIN_VX * d['s'] * dt) / aspect
        if d['y'] >= d['g']:
            if len(sc['ripples']) < MAX_RIPPLES and r() < 0.5:
                sc['ripples'].append({'x': d['x'], 'y': d['g'], 'age': 0.0})
            d['y'] = -r() * 0.3
            d['x'] = r() * 1.3 - 0.2
            d['g'] = HORIZON + 0.04 + r() * (0.96 - HORIZON)
    for p in sc['ripples']:
        p['age'] += dt
    sc['ripples'] = [p for p in sc['ripples'] if p['age'] < RIPPLE_S]


def shade(c, k):
    return (min(255, c[0] * k), min(255, c[1] * k), min(255, c[2] * k))


def sky_color(k, f):
    # Sky colour from the top (k = 0) to the horizon (k = 1); f is the lightning flash.
    lit = 110 * f * (0.5 + 0.5 * k)
    return (min(255, 6 + 30 * k + lit), min(255, 9 + 36 * k + lit), min(255, 18 + 40 * k + lit * 1.05))


def edge(tr, u):
    return tr['y0'] + tr['amp'] * math.sin(u * tr['fr'] + tr['ph'])


def draw_line(g, x0, y0, x1, y1, w, c):
    n = max(1, math.ceil(max(abs(x1 - x0), abs(y1 - y0))))
    for i in range(n + 1):
        g.rect(x0 + ((x1 - x0) * i) / n, y0 + ((y1 - y0) * i) / n, w, w, c)


def draw_scene(g, W, H, sc, t):
    f = sc['flash']
    amb = 0.85 + 0.5 * f
    hz = jround(H * HORIZON)
    for y in range(0, hz, 2):
        g.rect(0, y, W, 2, sky_color(y / hz, f))
    # Clouds: stacks of puffs, light on top and dark underneath.
    for c in sc['clouds']:
        for p in c['puffs']:
            cx, cy = c['x'] * W + p['dx'] * c['sc'] * H, c['y'] * H + p['dy'] * c['sc'] * H
            rx, ry = p['rx'] * c['sc'] * H, p['ry'] * c['sc'] * H
            dy = -ry
            while dy <= ry:
                half = rx * math.sqrt(1 - (dy / ry) * (dy / ry))
                k = (dy + ry) / (2 * ry)
                lit = 100 * f * (1 - 0.5 * k)
                g.rect(cx - half, cy + dy, 2 * half, 1, (min(255, 96 - 62 * k + lit), min(255, 106 - 66 * k + lit),
                                                         min(255, 128 - 72 * k + lit * 1.05)))
                dy += 1
    # Hills in the haze.
    for h in sc['hills']:
        for x in range(W):
            u = x / W
            top = (h['base'] + h['a1'] * math.sin(u * h['f1'] + h['p1']) + h['a2'] * math.sin(u * h['f2'] + h['p2'])) * H
            g.rect(x, top, 1, (HORIZON + 0.07) * H - top, shade(h['c'], amb))
    # Terraces, far to near: a green bund on the edge, sky-coloured water below, seedlings in rows.
    sky = sky_color(0.92, f)
    water = (sky[0] * 0.5, sky[1] * 0.65, sky[2] * 0.7)
    for i in range(NT):
        tr = sc['terraces'][i]
        nx = sc['terraces'][i + 1] if i + 1 < NT else None
        bund = max(1, jround(H * 0.006 * (1 + i * 0.4)))
        bund_c = shade((120, 200, 80), amb * (0.8 + 0.1 * i))
        for x in range(0, W, 2):
            e = edge(tr, (x + 1) / W) * H
            en = edge(nx, (x + 1) / W) * H if nx else H
            bh = (en - e) / 3
            for s in range(3):
                g.rect(x, e + bh * s, 2, bh + 1,
                       shade(water, (1 - 0.15 * s) * (1 + 0.25 * math.sin(t * 1.6 + x * 0.35 + s * 2.1 + i * 1.7))))
            g.rect(x, e + bund, 2, 1, shade(water, 0.4))
            g.rect(x, e, 2, bund, bund_c)
        th = max(1, jround(H * (0.012 + 0.006 * i)))
        tw = 2 if i > 2 else 1
        for tf in tr['tufts']:
            e = edge(tr, tf['x']) * H
            en = edge(nx, tf['x']) * H if nx else H
            yy = e + bund + tf['d'] * max(0, en - e - bund - th)
            sway = math.sin(t * 1.8 + tf['ph'] + tf['x'] * 6) * 0.6
            g.rect(tf['x'] * W + sway, yy, tw, th,
                   shade((150, 230, 90) if tf['ph'] > 3 else (60, 170 + 10 * i, 70), amb * (0.85 + 0.1 * i)))
    # Ripples where the drops land.
    for p in sc['ripples']:
        a = p['age'] / RIPPLE_S
        rad = a * 0.03 * H
        for j in range(14):
            ang = (j / 14) * 6.283
            g.rect(p['x'] * W + math.cos(ang) * rad, p['y'] * H + math.sin(ang) * rad * 0.4, 1, 1,
                   shade((220, 235, 250), (1 - a) * amb))
    # Sala hut: thatched roof on four posts, a warm lamp inside.
    cx, fl = SALA['x'] * W, SALA['y'] * H
    rb, rh = fl - 0.08 * H, max(3, jround(0.09 * H))
    for i in range(rh):
        half = (0.11 * H * (i + 1)) / rh
        g.rect(cx - half, rb - rh + i, 2 * half, 1, shade((230, 180, 100) if i < 2 else (190, 140, 72), amb))
    pw = max(1, jround(0.008 * H))
    for ox in (-0.08, -0.027, 0.027, 0.08):
        g.rect(cx + ox * H, rb, pw, 0.08 * H, shade((150, 110, 64), amb))
    g.rect(cx - 0.09 * H, fl, 0.18 * H, max(1, jround(0.008 * H)), shade((170, 120, 70), amb))
    lamp = 0.8 + 0.2 * math.sin(t * 7)
    g.rect(cx - 1, rb + 0.03 * H, 3, 3, (255 * lamp, 190 * lamp, 90 * lamp))
    # Palms leaning in the wind.
    for p in PALMS:
        bx, by, h = p['x'] * W, p['y'] * H, p['h'] * H
        sway = math.sin(t * 0.9 + p['ph']) * 0.02 * H
        tw = max(2, jround(0.018 * H))
        n = 24
        tx, ty = bx, by
        for k in range(n + 1):
            u = k / n
            tx = bx + p['lean'] * H * u + sway * u * u
            ty = by - h * u
            g.rect(tx, ty, tw, 3, shade((160, 120, 76), amb))
        length, lw = 0.16 * H, max(1, jround(0.011 * H))
        for j in range(7):
            a = -3.3 + j * 0.58 + math.sin(t * 1.3 + p['ph'] + j) * 0.08
            px, py = tx, ty
            for s in range(1, 9):
                d = (length * s) / 8
                fx, fy = tx + math.cos(a) * d, ty + math.sin(a) * d + 0.6 * (s / 8) * (s / 8) * length
                draw_line(g, px, py, fx, fy, lw, shade((70, 200, 100), amb * (1 - 0.3 * (s / 8))))
                px, py = fx, fy
    # Lightning.
    if sc['bolt']:
        bw = max(2, jround(0.006 * H))
        for pts in (sc['bolt']['pts'], sc['bolt']['fork']):
            for i in range(1, len(pts)):
                draw_line(g, pts[i - 1][0] * W, pts[i - 1][1] * H, pts[i][0] * W, pts[i][1] * H, bw, (235, 240, 255))
    # Rain streaks, slanted with the wind.
    n = DROPS if sc['heavy'] else DROPS_LIGHT
    length = max(2, jround(H * 0.05))
    for i in range(n):
        d = sc['drops'][i]
        for k in range(length):
            y = d['y'] * H - k
            if y < 0:
                break
            g.rect(d['x'] * W - k * (RAIN_VX / RAIN_VY), y, 1, 1,
                   shade((200, 225, 245), (0.75 + 0.4 * f) * (1 - (0.7 * k) / length)))


# ---------- terminal canvas: 2 square pixels per cell, stacked ----------
class Canvas:
    def __init__(self, cols, rows):
        self.cols, self.rows = cols, rows
        self.W, self.H = cols, rows * 2
        self.px = [[(0, 0, 0)] * self.W for _ in range(self.H)]

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, math.floor(x)), max(0, math.floor(y))
        x1 = min(self.W, max(math.floor(x) + 1, math.floor(x + w)))
        y1 = min(self.H, max(math.floor(y) + 1, math.floor(y + h)))
        if x0 >= x1 or y0 >= y1:
            return
        c = (int(c[0]), int(c[1]), int(c[2]))
        for yy in range(y0, y1):
            row = self.px[yy]
            row[x0:x1] = [c] * (x1 - x0)

    def render(self, color=True):
        out = []
        n = len(RAMP)
        for r in range(self.rows):
            top, bot = self.px[r * 2], self.px[r * 2 + 1]
            line, last = [], None
            for x in range(self.cols):
                a, b = top[x], bot[x]
                c = a if max(a) >= max(b) else b
                lum = max(c) / 255
                ch = RAMP[int(min(max((lum ** 0.75) * 1.1, 0), 0.999) * n)]
                if color and ch != ' ':
                    k = (0.45 + 0.75 * lum) / max(lum, 1e-3) / 255
                    col = tuple(min(255, int(v * k * 255)) for v in c)
                    if col != last:
                        line.append('\x1b[38;2;%d;%d;%dm' % col)
                        last = col
                line.append(ch)
            out.append(''.join(line))
        return ('\x1b[0m\r\n' if color else '\n').join(out)


def finite(text):
    """argparse type: a finite number."""
    try:
        v = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError('invalid number: %r' % text)
    if not math.isfinite(v):
        raise argparse.ArgumentTypeError('must be a finite number')
    return v


def read_keys(fd):
    """Return the keys waiting on fd, or None at end of input.

    A lone Esc comes back as the ESC character. Arrow keys and other escape sequences are dropped, so they
    do not quit the app.
    """
    data = os.read(fd, 1024).decode(errors='ignore')
    if not data:
        return None
    keys, i = [], 0
    while i < len(data):
        if data[i] == '\x1b' and data[i + 1:i + 2] in ('[', 'O'):
            i += 2
            while i < len(data) and not '@' <= data[i] <= '~':
                i += 1
        else:
            keys.append(data[i])
        i += 1
    return keys


def stop_on_signal(signum, frame):
    raise SystemExit(128 + signum)


def main():
    ap = argparse.ArgumentParser(description='ASCII monsoon rice terraces in the terminal.')
    ap.add_argument('--frame', action='store_true', help='run the storm for --t seconds, print one plain-text frame and exit')
    ap.add_argument('--t', type=finite, default=6, help='seconds to run before --frame prints (default 6)')
    ap.add_argument('--light', action='store_true', help='start with light rain')
    ap.add_argument('--strike', action='store_true', help='start with a lightning strike')
    ap.add_argument('--version', action='version', version='%(prog)s 1.0.0')
    args = ap.parse_args()

    sc = make_scene()
    if args.light:
        sc['heavy'] = False

    if args.frame:
        size = shutil.get_terminal_size((100, 30))
        cv = Canvas(size.columns, max(1, size.lines - 1))
        for _ in range(int(min(60, max(0, args.t)) * 30)):
            step_scene(sc, 1 / 30, cv.W / cv.H)
        if args.strike:
            strike(sc)
        draw_scene(cv, cv.W, cv.H, sc, args.t)
        print(cv.render(color=False))
        return

    if args.strike:
        strike(sc)
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.stderr.write('monsoon.py: needs an interactive terminal (use --frame for plain text)\n')
        sys.exit(2)
    try:
        import termios
        import tty
    except ImportError:
        termios = None
    fd = sys.stdin.fileno()
    old = None
    if termios:
        try:
            old = termios.tcgetattr(fd)
            tty.setcbreak(fd)
        except termios.error as err:
            sys.stderr.write('monsoon.py: cannot read keys from this terminal: %s\n' % err)
            sys.exit(2)
    for name in ('SIGTERM', 'SIGHUP'):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), stop_on_signal)
    sys.stdout.write('\x1b[?1049h\x1b[?25l')
    paused, sim_t, last_size = False, 0.0, None
    last_t = time.monotonic()
    try:
        while True:
            quit_now = False
            if old is not None and select.select([sys.stdin], [], [], 0)[0]:
                keys = read_keys(fd)
                quit_now = keys is None
                for key in keys or ():
                    if key in ('q', 'Q', '\x1b'):
                        quit_now = True
                    elif key in ('r', 'R'):
                        sc['heavy'] = not sc['heavy']
                    elif key in ('l', 'L'):
                        strike(sc)
                    elif key == ' ':
                        paused = not paused
            if quit_now:
                break
            t = time.monotonic()
            dt = min(0.05, t - last_t)
            last_t = t
            size = shutil.get_terminal_size((100, 30))
            if size != last_size:
                sys.stdout.write('\x1b[2J')
                last_size = size
            cv = Canvas(size.columns, max(1, size.lines - 1))
            if not paused:
                sim_t += dt
                step_scene(sc, dt, cv.W / cv.H)
            draw_scene(cv, cv.W, cv.H, sc, sim_t)
            status = f"{sc['strikes']} strikes · {'heavy' if sc['heavy'] else 'light'} rain" + (' · paused' if paused else '')
            sys.stdout.write('\x1b[H' + cv.render() + '\x1b[0m\r\n\x1b[2K' + status[:size.columns])
            sys.stdout.flush()
            time.sleep(1 / 15)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            sys.stdout.write('\x1b[0m\x1b[?25h\x1b[?1049l')
            sys.stdout.flush()
        except OSError:
            pass
        if old is not None:
            try:
                termios.tcsetattr(fd, termios.TCSADRAIN, old)
            except termios.error:
                pass


if __name__ == '__main__':
    main()
