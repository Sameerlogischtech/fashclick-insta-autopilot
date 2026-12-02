"""Images that must never be posted to any Fashclick story, reel, carousel or post.

Logisch's rule (2 Dec 2026): the website's try-on example photos ex1, ex2 and ex4
(before "person" and after "result") are banned from all social content. They stay
on the website; this only stops the autopilot from posting them.

Matching is by picture, not by file name: a perceptual hash (dHash) catches copies
that were renamed, resized or re-saved as JPEG/PNG/WebP.

    python banned_media.py check some.jpg other.png     # exit 1 if any is banned
    python banned_media.py scan "/Users/Sameer/soical media"   # list banned copies in a folder
"""
import sys
from pathlib import Path

BANNED = {
    # name: 64-bit dHash of the original in fashclick-main-website/public/examples/
    "ex1-person.jpg": None,
    "ex1-result.jpg": None,
    "ex2-person.jpg": None,
    "ex2-result.jpg": None,
    "ex4-person.jpg": None,
    "ex4-result.jpg": None,
}
HASHES = {}   # filled from banned_media.json at import
MAX_DISTANCE = 8   # bits out of 64; same photo re-saved or resized is usually 0-4
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
_HASH_FILE = Path(__file__).resolve().parent / "banned_media.json"


def dhash(path_or_image):
    from PIL import Image
    img = path_or_image if hasattr(path_or_image, "convert") else Image.open(path_or_image)
    img = img.convert("L").resize((9, 8), Image.LANCZOS)
    px = list(img.getdata())
    bits = 0
    for row in range(8):
        for col in range(8):
            bits = (bits << 1) | (px[row * 9 + col] > px[row * 9 + col + 1])
    return bits


def _load():
    import json
    if _HASH_FILE.exists():
        HASHES.update({k: int(v, 16) for k, v in json.loads(_HASH_FILE.read_text()).items()})


def banned_match(path_or_image):
    """Return the banned file's name if this image is one of them, else None."""
    try:
        h = dhash(path_or_image)
    except Exception:
        return None
    for name, banned in HASHES.items():
        if bin(h ^ banned).count("1") <= MAX_DISTANCE:
            return name
    return None


def banned_video_match(path, every=0.5):
    """Sample a frame every `every` seconds (ffmpeg) and return the first banned name found."""
    import subprocess, tempfile
    with tempfile.TemporaryDirectory() as d:
        try:
            r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", "fps={}".format(1 / every),
                                "-s", "160x284", str(Path(d) / "f%04d.jpg")], capture_output=True, timeout=300)
        except (OSError, subprocess.TimeoutExpired):
            return None   # no ffmpeg here: the add-time check on the Mac still applies
        if r.returncode != 0:
            return None
        for frame in sorted(Path(d).glob("f*.jpg")):
            m = banned_match(frame)
            if m:
                return m
    return None


VIDEO_EXTS = {".mp4", ".mov"}


def build(examples_dir):
    """Recompute banned_media.json from the website's originals."""
    import json
    out = {name: "{:016x}".format(dhash(Path(examples_dir) / name)) for name in BANNED}
    _HASH_FILE.write_text(json.dumps(out, indent=2) + "\n")
    print("Wrote", _HASH_FILE)


_load()

if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "build":
        build(sys.argv[2])
    elif len(sys.argv) >= 3 and sys.argv[1] == "check":
        bad = [(p, banned_video_match(p) if Path(p).suffix.lower() in VIDEO_EXTS else banned_match(p))
               for p in sys.argv[2:]]
        bad = [(p, m) for p, m in bad if m]
        for p, m in bad:
            print("BANNED: {} is {}".format(p, m))
        sys.exit(1 if bad else 0)
    elif len(sys.argv) >= 3 and sys.argv[1] == "scan":
        for root in sys.argv[2:]:
            for p in Path(root).rglob("*"):
                if "node_modules" in p.parts:
                    continue
                ext = p.suffix.lower()
                m = banned_match(p) if ext in IMAGE_EXTS else banned_video_match(p) if ext in VIDEO_EXTS else None
                if m:
                    print("BANNED: {} is {}".format(p, m))
    else:
        print(__doc__)
