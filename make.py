"""Signs the film and cuts it for the web.

python make.py try  <film.mp4> <out.png> <seconds> ...   look at single moments
python make.py sign <film.mp4> <signed.mkv>              the film with the signature, almost lossless
python make.py cut  <signed.mkv> <folder>                HLS: AV1 and H.264 in four sizes, one sound track

Needs ffmpeg with libsvtav1 and libx264, numpy, opencv and Pillow.
"""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1600, 900, 12                      # the film has 12 drawings a second, each one shown twice
CHALK, RED = np.array([214, 206, 200], np.float32), np.array([135, 0, 0], np.float32)
SERIF = "/System/Library/Fonts/Supplemental/Georgia.ttf"
CREDIT = "Music contains samples from Sonatina Symphonic Orchestra by Mattias Westlund, Creative Commons Sampling Plus 1.0"
LETTERS = [[[(0, 1), (.03, 0), (.66, 1), (.70, -.02)]],                          # N
           [[(.78, 1.16), (1.28, -.18)]],                                        # /
           [[(1.34, 1), (1.70, -.02), (2.06, 1)], [(1.47, .64), (1.94, .62)]]]   # A
WIDE = 2.06
FIRST, EVERY = 84, 60 * FPS                    # the mark appears after 7 seconds and is drawn anew each minute
LAST, END = 6966, 7068                         # it leaves at 580.5 s; the film ends at 589 s


def clamp(x): return float(min(1, max(0, x)))


def strokes(shape, lines, x, y, size, seed, width, share=1.0):
    """Pencil lines: two loose passes that shiver a little from drawing to drawing."""
    r, k = np.random.default_rng(seed), 3
    a = np.zeros((shape[0] * k, shape[1] * k), np.uint8)
    for line in lines:
        for go in range(2):
            p = np.array([(x + u * size, y + v * size) for u, v in line], np.float32) + r.normal(0, .011 * size + .25, (len(line), 2))
            seg = np.hypot(*np.diff(p, axis=0).T); left = seg.sum() * share; out = [p[0]]
            for i, s in enumerate(seg):
                if left <= 0: break
                out.append(p[i] + (p[i + 1] - p[i]) * min(1, left / s)); left -= s
            cv2.polylines(a, [np.round(np.array(out) * k * 16).astype(np.int32)], False, 255 if not go else 170, max(1, round(width * k * (1 if not go else .55))), cv2.LINE_AA, 4)
    a = cv2.resize(a, shape[::-1], interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    grain = cv2.GaussianBlur(r.random(shape).astype(np.float32), (0, 0), .7)
    return a * np.clip(.35 + 1.5 * (grain - .15), .45, 1)


def text(shape, s, size, x, y, anchor):
    im = Image.new("L", shape[::-1], 0); ImageDraw.Draw(im).text((x, y), s, 255, ImageFont.truetype(SERIF, size), anchor=anchor)
    return np.asarray(im).astype(np.float32) / 255


def lay(im, mask, colour, g=1.0): m = (mask * g)[..., None]; return im * (1 - m) + colour * m


def signature(im, t, x, y, size, seed, g):
    """N/A drawn by a bouncing ball. t: drawings since it began. Each landing draws one letter."""
    shape, hop = im.shape[:2], 7
    for i, lines in enumerate(LETTERS):
        share = clamp((t - hop * (i + 1) + 1) / 4)
        if share: im = lay(im, strokes(shape, lines, x, y, size, seed * 10 + i, max(1.5, size * (.055 if size < 100 else .068)), share), CHALK, g)
    if t < hop * 5:
        spots = [(-1.1, -1.5), (.35, -.12), (1.05, -.32), (1.70, -.18), (3.0, -1.0)]; n = min(int(t // hop), 3); u = t / hop - n
        a, b = spots[n], spots[n + 1]; up = (0, .55, .5, 1.0)[n]; u = min(u, 1.0) if n < 3 else u
        bx, by = x + size * (a[0] + (b[0] - a[0]) * u), y + size * (a[1] + (b[1] - a[1]) * u ** (2 if n == 0 else 1) - 4 * up * u * (1 - u)) - size * .14
        r = size * .14; q = g * clamp((t + 1) / 3) * clamp((hop * 4.6 - t) / 4); yy, xx = np.mgrid[:shape[0], :shape[1]]; d = np.hypot(xx - bx, yy - by); aa = lambda v: np.clip(v + .5, 0, 1)
        im = lay(im, aa(r - d).astype(np.float32), RED * 1.25, q); w = max(.7, r * .11); turn = t * .5; c, s = np.cos(turn), np.sin(turn); px, py = (xx - bx) * c + (yy - by) * s, -(xx - bx) * s + (yy - by) * c
        seam = np.maximum.reduce([aa(w - abs(d - r)), aa(w * .7 - abs(px)) * (d < r), aa(w * .7 - abs(py)) * (d < r)]); im = lay(im, seam.astype(np.float32), CHALK, q * .9)
    return im


def corner(im, i):
    """The mark at the lower right, a mirror of the film's captions."""
    if not FIRST <= i < LAST: return im
    t = (i - FIRST) % EVERY; gone = min(EVERY - t, LAST - i); g = clamp(gone / 8)
    y0, x0 = 740, 1330; a = im[y0:880, x0:].astype(np.float32); shape = a.shape[:2]; seed = i // 3 % 5
    yy, xx = np.mgrid[:shape[0], :shape[1]]
    shade = np.clip((xx - 20) / 110, 0, 1) * np.clip(yy / 40, 0, 1) * np.clip((140 - yy) / 26, 0, 1) * g * clamp(t / 10); a *= (1 - .55 * shade)[..., None]
    a = signature(a, t, 102, 30, 42, seed, .72 * g)
    w = text(shape, "asadi.io", 25, 189, 109, "rs"); w *= np.clip((clamp((t - 24) / 10) * 130 + 90 - xx) / 14, 0, 1); a = lay(a, w, CHALK, .66 * g)
    bar = np.clip(2.0 - abs(xx - 204 - 1.2 * np.sin(yy * .07 + i // 2)), 0, 1) * np.clip((yy - 30) / 5, 0, 1) * np.clip((113 - yy) / 5, 0, 1) * np.clip((clamp((t - 20) / 8) * 90 + 28 - yy) / 6, 0, 1); a = np.maximum(a, (bar * g)[..., None] * RED * 1.15)
    im[y0:880, x0:] = np.clip(a, 0, 255).astype(np.uint8); return im


def last_page(im, i):
    """After the final drawing the ball signs the dark screen."""
    t = i - 6983
    if t < 0: return im
    g = clamp((END - 3 - i) / 9); a = im.astype(np.float32); size = 170; x = (W - WIDE * size) / 2
    a = signature(a, t, x, 330, size, i // 3 % 5, .92 * g)
    a = lay(a, text((H, W), "asadi.io", 46, W // 2, 610, "ms"), CHALK, .85 * g * clamp((t - 24) / 8)); a = lay(a, text((H, W), CREDIT, 19, W // 2, 840, "ms"), CHALK, .5 * g * clamp((t - 30) / 8))
    return np.clip(a, 0, 255).astype(np.uint8)


def page(im, i): return last_page(corner(im, i), i)


def drawings(film, start=0, n=END):
    """The film's drawings as RGB, black after the end."""
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", film, "-vf", f"select='not(mod(n,2))*gte(n,{start * 2})',scale=in_color_matrix=bt709:in_range=tv,format=rgb24", "-fps_mode", "passthrough", "-frames:v", str(n), "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    for i in range(start, start + n):
        b = p.stdout.read(W * H * 3); yield i, np.frombuffer(b, np.uint8).reshape(H, W, 3).copy() if len(b) == W * H * 3 else np.zeros((H, W, 3), np.uint8)
    p.stdout.close(); p.wait()


BT709 = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]


def sign(film, out):
    e = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", film, "-map", "0:v", "-map", "1:a", "-af", f"apad=whole_dur={END / FPS}",
                          "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p10le", "-c:v", "ffv1", "-level", "3", "-slices", "16", "-threads", "8", *BT709, "-c:a", "flac", out], stdin=subprocess.PIPE)
    for i, im in drawings(film): e.stdin.write(page(im, i).tobytes())
    e.stdin.close(); sys.exit(e.wait())


AV1, H264 = {900: 35, 720: 38, 540: 40, 360: 44}, {900: 28, 720: 29, 540: 29, 360: 30}      # height: quality, lower is better
PIECE = 4                                      # seconds in a segment, each starts with a full picture


def encode(film, folder, codec, h, q):
    out = f"{folder}/{codec}-{h}" if h else f"{folder}/sound"; os.makedirs(out, exist_ok=True)
    if os.path.exists(f"{out}/list.m3u8"): return out      # delete a folder to cut it again
    if codec == "av1": c = ["-c:v", "libsvtav1", "-preset", "4", "-crf", str(q), "-svtav1-params", "tune=0:enable-variance-boost=1:variance-boost-strength=2", "-pix_fmt", "yuv420p10le", "-tag:v", "av01"]
    elif codec == "h264": c = ["-c:v", "libx264", "-preset", "slower", "-crf", str(q), "-profile:v", "high", "-refs", "4", "-sc_threshold", "0", "-x264-params", "aq-mode=3:aq-strength=0.9", "-pix_fmt", "yuv420p", "-tag:v", "avc1"]
    v = ["-map", "0:v", "-vf", f"scale=-2:{h}:flags=lanczos,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709", *c, "-g", str(PIECE * FPS), "-keyint_min", str(PIECE * FPS), *BT709] if h else ["-map", "0:a", "-c:a", "aac_at", "-b:a", "160k", "-ar", "48000"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", film, *v, "-f", "hls", "-hls_time", str(PIECE), "-hls_playlist_type", "vod", "-hls_segment_type", "fmp4", "-hls_flags", "independent_segments",
                    "-hls_fmp4_init_filename", "start.mp4", "-hls_segment_filename", f"{out}/%03d.mp4", f"{out}/list.m3u8"], check=True)
    return out


def rate(d):
    """Peak and average bits per second, measured on the segments."""
    t = [float(x[8:].split(",")[0]) for x in open(f"{d}/list.m3u8") if x.startswith("#EXTINF:")]; b = [os.path.getsize(f"{d}/{i:03d}.mp4") * 8 for i in range(len(t))]
    return max(x / s for x, s in zip(b, t) if s > 1), sum(b) / sum(t)


def codec_name(d, codec):
    q = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", f"{d}/list.m3u8"], capture_output=True, text=True).stdout)["streams"][0]; level = q["level"]
    return f"av01.0.{level:02d}M.10" if codec == "av1" else f"avc1.6400{level:02x}"


def cut(film, folder):
    jobs = [("av1", h, q) for h, q in AV1.items()] + [("h264", h, q) for h, q in H264.items()] + [("aac", 0, 0)]
    with ThreadPoolExecutor(4) as ex: done = list(ex.map(lambda j: encode(film, folder, *j), jobs))
    sound = rate(done[-1]); page = ["#EXTM3U", "#EXT-X-VERSION:7", "#EXT-X-INDEPENDENT-SEGMENTS", "", '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="sound",NAME="Score",DEFAULT=YES,AUTOSELECT=YES,CHANNELS="2",URI="sound/list.m3u8"', ""]
    for d, (codec, h, _) in sorted(zip(done[:-1], jobs), key=lambda x: (x[1][0], x[1][1] != 720, -x[1][1])):      # players start with the first one: 720
        top, mean = rate(d); page += [f'#EXT-X-STREAM-INF:BANDWIDTH={top + sound[0]:.0f},AVERAGE-BANDWIDTH={mean + sound[1]:.0f},CODECS="{codec_name(d, codec)},mp4a.40.2",RESOLUTION={h * 16 // 9}x{h},FRAME-RATE={FPS}.000,VIDEO-RANGE=SDR,AUDIO="sound"', f"{os.path.basename(d)}/list.m3u8"]
    open(f"{folder}/film.m3u8", "w").write("\n".join(page) + "\n")


if __name__ == "__main__":
    what, *a = sys.argv[1:]
    if what == "try":
        rows = []
        for s in a[2:]: i = round(float(s) * FPS); rows += [page(im, k) for k, im in drawings(a[0], i, 1)]
        Image.fromarray(np.vstack(rows)).save(a[1])
    elif what == "sign": sign(*a)
    elif what == "cut": cut(*a)
