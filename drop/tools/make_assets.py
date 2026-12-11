"""キャラクターの元イラストから、ころころドロップ用の小さな画像を作って index.html に埋め込む。

  python3 drop/tools/make_assets.py

- キャラ 2 人（白ふちのシール風。画面下で VS で向かい合ってパタパタ動く・タイトル画面）
- 背景（試合ごとにランダム）
を WebP / JPEG にして data URI にし、index.html の /*ASSETS*/ ... /*/ASSETS*/ の間を書きかえる。
"""
import base64, io, pathlib, re
from PIL import Image, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
A = ROOT / "assets"


def sticker(im, h, border=24):
    """高さ h に縮めてから、まわりに白い余白（ふち）をつける。
    ふちは広めにとって、細かいでこぼこやすき間をならした「ざっくり」した切り抜きにする。"""
    # うすいノイズ（ほぼ透明な点）は無視して、はっきり見える部分で切り抜く
    im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox())
    a0 = im.getchannel("A").point(lambda v: v if v > 40 else 0)
    im.putalpha(a0)
    im = im.resize((round(im.width * h / im.height), h), Image.LANCZOS)
    pad = border + 6
    c = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0))
    c.paste(im, (pad, pad), im)
    a = c.getchannel("A").point(lambda v: 255 if v > 40 else 0)
    # ふくらませる → 大きくぼかす → しきい値、で角やへこみが丸くなる
    a = a.filter(ImageFilter.MaxFilter(border * 2 + 1))
    a = a.filter(ImageFilter.GaussianBlur(border * 0.45)).point(lambda v: 255 if v > 110 else 0)
    a = a.filter(ImageFilter.GaussianBlur(1.2))
    white = Image.new("RGBA", c.size, (255, 255, 255, 255))
    white.putalpha(a)
    white.alpha_composite(c)
    return white


def jpg(im, w):
    im = im.convert("RGB").resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=78, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def uri(im, h):
    im = im.crop(im.getbbox())
    w = round(im.width * h / im.height)
    im = im.resize((w, h), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=88, method=6)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()


# キャラを増やすときは assets/ に背景が透明な PNG / WebP を入れて、ここに 1 行たす。
# (id, なまえ, ファイル, たいりょく[, ダメージを受けたときの表情ファイル])
# 表情ファイルがあるキャラは、こうげきを受けると 画像が クルッと裏返って その表情になる
CHARS = [
    ("teru", "てるしのくん", "terushino-original.png", 12000, "terushino-sad-original.png"),
    ("wani", "ワニ", "wani-original.png", 12000, "wani-sad-original.png"),
    ("mongoose", "マングース", "mongoose-original.png", 12000, "mongoose-sad-original.png"),
    ("tv", "テレビ", "tv-original.png", 12000, "tv-sad-original.png"),
    ("girl", "女の子", "girl-original.png", 12000, "girl-sad-original.png"),
    ("cactus", "サボテン", "cactus-original.png", 12000, "cactus-sad-original.png"),
]

# 背景もファイルを assets/ に入れて 1 行たすと、試合ごとのランダムに入る
BGS = ["bg-seaside-original.png", "bg-school-original.png", "bg-town-original.png"]

assets = {}
bgs = [jpg(Image.open(A / f), 1365) for f in BGS]
chars = []
for cid, name, file, hp, *hurt in CHARS:
    im = Image.open(A / file).convert("RGBA")
    assets[cid] = uri(sticker(im, 300), 320)
    extra = ""
    if hurt:
        h = uri(sticker(Image.open(A / hurt[0]).convert("RGBA"), 300), 320)
        assets[cid + "-hurt"] = h
        extra = f",hurt:'{h}'"
    chars.append(f"{{id:'{cid}',name:'{name}',hp:{hp},img:'{assets[cid]}'{extra}}}")
js = ("/*ASSETS*/const BGS=[" + ",".join(f"'{b}'" for b in bgs) + "];const CHARS=[" + ",".join(chars) + "];/*/ASSETS*/")

html = (ROOT / "index.html").read_text(encoding="utf-8")
html, n = re.subn(r"/\*ASSETS\*/.*?/\*/ASSETS\*/", lambda m: js, html, flags=re.S)
assert n == 1, "marker not found"
(ROOT / "index.html").write_text(html, encoding="utf-8")
print({k: len(v) for k, v in assets.items()}, [len(b) for b in bgs])
