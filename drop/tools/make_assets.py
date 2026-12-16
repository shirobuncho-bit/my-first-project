"""キャラクターの元イラストから、ゲーム用の小さな画像を作る。

  python3 drop/tools/make_assets.py

- キャラ 2 人（白ふちのシール風。画面下で VS で向かい合ってパタパタ動く・タイトル画面）
- 背景（試合ごとにランダム）
を WebP / JPEG にして drop/img/ に書き出し、index.html の /*ASSETS*/ ... /*/ASSETS*/（キャラ）と /*BG*/ ... /*/BG*/（背景）の間に
その ファイル名（?v=中身の ハッシュ。絵を かえると かわるので、スマホに 古い絵が のこらない）を 書きこむ。
（前は 画像を index.html の中に うめこんで いたが、ページが 約 880KB に なり、スマホの 回線では
 よみこみが おわらず プログラムが うごかない ことが あったので、べつの ファイルに した）
"""
import hashlib, io, pathlib, re
from PIL import Image, ImageEnhance, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
A = ROOT / "assets"
IMG = ROOT / "img"
IMG.mkdir(exist_ok=True)
for old in IMG.glob("*"):
    old.unlink()


def save(name, data):
    (IMG / name).write_bytes(data)
    return f"img/{name}?v={hashlib.sha1(data).hexdigest()[:8]}"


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


def kage(im, h, border=24, screen=False, white=False):
    """アコークロー モードの かげえ。sticker と おなじ 大きさ・いちに、しろい ふちなしで こい かげいろの シルエット。
    キャラの 中の しろい ところ（目の ひかり など）は くりぬいて すける（かげえしばいの すかしぼり）"""
    im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox())
    a0 = im.getchannel("A").point(lambda v: v if v > 40 else 0)
    im.putalpha(a0)
    im = im.resize((round(im.width * h / im.height), h), Image.LANCZOS)
    pad = border + 6
    c = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0))
    c.paste(im, (pad, pad), im)
    r, g, b, a = c.split()
    # しろさ（緑と青の へいきん）が たかい ところほど すける
    w = Image.merge("RGB", (r, g, b)).convert("L", (0, .5, .5, 0))
    hole = w.point(lambda v: 0 if v > 238 else 255 if v < 215 else round((238 - v) / 23 * 255))
    from PIL import ImageChops
    a0 = a
    a = ImageChops.multiply(a, hole)
    if screen:
        # テレビ：画面の くりぬきに ある 顔（目・口）を なくし、画面ぜんたいが ぼんやり すける だけに する。
        # くりぬき（すける ところ）を ふくらませてから ちぢめて 顔の ぶぶんを うめ、ぼかして はんぶん くらい すかす
        clear = ImageChops.multiply(a0.point(lambda v: 255 if v > 128 else 0), a.point(lambda v: 255 if v < 128 else 0))
        k = 2 * round(h * .07) + 1
        scr = clear.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.MinFilter(k))
        scr = ImageChops.multiply(scr, a0.point(lambda v: 255 if v > 128 else 0))
        a = ImageChops.lighter(a, scr)  # 画面を いったん うめる
        blur = scr.filter(ImageFilter.GaussianBlur(h * .01))
        if white:  # いたい顔の とき：画面は しろっぽく ひかる（すけない）
            out = Image.composite(Image.new("RGBA", c.size, (236, 228, 212, 255)), Image.new("RGBA", c.size, (31, 18, 12, 255)), blur)
            out.putalpha(a)
            return out
        a = ImageChops.multiply(a, blur.point(lambda v: 255 - round(v * .6)))
    out = Image.new("RGBA", c.size, (31, 18, 12, 255))
    out.putalpha(a)
    return out


def kage_uri(im, h, name, screen=False, white=False):
    """sticker と おなじ きりぬき・大きさに して、ふつうの 絵と ぴったり かさなる ように する"""
    st = sticker(im, 300)
    bb = st.getbbox()
    k = kage(im, 300, screen=screen, white=white).crop(bb)
    w = round(k.width * h / k.height)
    k = k.resize((w, h), Image.LANCZOS)
    buf = io.BytesIO()
    k.save(buf, "WEBP", quality=88, method=6)
    return save(name + ".webp", buf.getvalue())


def jpg(im, w, name):
    im = im.convert("RGB").resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=78, optimize=True, progressive=True)
    return save(name + ".jpg", buf.getvalue())


def uri(im, h, name):
    im = im.crop(im.getbbox())
    w = round(im.width * h / im.height)
    im = im.resize((w, h), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=88, method=6)
    return save(name + ".webp", buf.getvalue())


# キャラを増やすときは assets/ に背景が透明な PNG / WebP を入れて、ここに 1 行たす。
# (id, なまえ, ファイル, たいりょく[, ダメージを受けたときの表情ファイル])
# 表情ファイルがあるキャラは、こうげきを受けると 画像が クルッと裏返って その表情になる
CHARS = [
    ("teru", "てるしのくん", "terushino-original.png", 4000, "terushino-sad-original.png"),
    ("wani", "ワニ", "wani-original.png", 4000, "wani-sad-original.png"),
    ("mongoose", "マングース", "mongoose-original.png", 4000, "mongoose-sad-original.png"),
    ("tv", "テレビ", "tv-original.png", 4000, "tv-sad-original.png"),
    ("girl", "女の子", "girl-original.png", 4000, "girl-sad-original.png"),
    ("cactus", "サボテン", "cactus-original.png", 4000, "cactus-sad-original.png"),
]

# アコークローの かげえで 顔を けして 画面が ぼんやり すける だけに する キャラ（テレビ）。いたい顔の ときは 画面が しろっぽく なる
SCREEN = {"tv"}
# 絵が くらく 見える キャラは 明るさを 上げる（1.0 が そのまま。白い ふちは かわらない）
BRIGHT = {"wani": 1.15, "girl": 1.12, "cactus": 1.12}
# 1まいの 絵だけ 色味が ちがう ときは 赤・緑・青を べつべつに かける（ふつうの顔を いたい顔の 緑に そろえる）
TINT = {
    "wani-original.png": (73 / 80, 119 / 108, 65 / 66),
    # サボテンの いたい顔を ふつうの顔の 緑と 砂に そろえる（2色で いちばん あう かけ算）
    "cactus-sad-original.png": (1.11, 1.044, 1.528),
}


def tint(im, file):
    k = TINT.get(file)
    if not k:
        return im
    r, g, b, a = im.split()
    r, g, b = (ch.point(lambda v, m=m: min(255, round(v * m))) for ch, m in zip((r, g, b), k))
    return Image.merge("RGBA", (r, g, b, a))


def bright(im, cid):
    k = BRIGHT.get(cid, 1.0)
    if k == 1.0:
        return im
    a = im.getchannel("A")
    im = ImageEnhance.Brightness(im.convert("RGB")).enhance(k).convert("RGBA")
    im.putalpha(a)
    return im


# 背景もファイルを assets/ に入れて 1 行たすと、試合ごとのランダムに入る
BGS = ["bg-seaside-original.png", "bg-school-original.png", "bg-town-original.png"]
# スマホ（たて長の 画面）用の たて長の 背景。ない 背景は たて長の 画面でも 横長の 絵を つかう
BGT = {
    "bg-seaside-original.png": "bg-seaside-tall-original.png",
    "bg-school-original.png": "bg-school-tall-original.png",
    "bg-town-original.png": "bg-town-tall-original.png",
}

assets = {}
bgs = [jpg(Image.open(A / f), 1365, f.replace("-original.png", "")) for f in BGS]
# たて長は スマホの 画面 くらいの はば（もとの 絵より 大きく しない）
bgt = [jpg(Image.open(A / BGT[f]), min(852, Image.open(A / BGT[f]).width), BGT[f].replace("-original.png", "")) if f in BGT else "" for f in BGS]


def top_color(path):
    """絵の いちばん上（スマホで 見える まんなか あたり）の 色。
    ホーム画面アプリの 時刻や電池の 帯を この色に して、背景と つなげる"""
    im = Image.open(path).convert("RGB")
    w, h = im.size
    band = im.crop((int(w * .3), 0, int(w * .7), max(2, h // 60))).resize((1, 1), Image.BOX)
    r, g, b = band.getpixel((0, 0))
    return f"#{r:02x}{g:02x}{b:02x}"


bgc = [top_color(A / f) for f in BGS]
bgct = [top_color(A / BGT[f]) if f in BGT else "" for f in BGS]
chars = []
for cid, name, file, hp, *hurt in CHARS:
    im = bright(tint(Image.open(A / file).convert("RGBA"), file), cid)
    assets[cid] = uri(sticker(im, 300), 320, cid)
    extra = f",kage:'{kage_uri(im, 320, cid + '-kage', cid in SCREEN)}'"
    if hurt:
        h = uri(sticker(bright(tint(Image.open(A / hurt[0]).convert("RGBA"), hurt[0]), cid), 300), 320, cid + "-hurt")
        assets[cid + "-hurt"] = h
        hk = kage_uri(bright(tint(Image.open(A / hurt[0]).convert("RGBA"), hurt[0]), cid), 320, cid + "-hurt-kage", cid in SCREEN, cid in SCREEN)
        extra += f",hurt:'{h}',hurtKage:'{hk}'"
    chars.append(f"{{id:'{cid}',name:'{name}',hp:{hp},img:'{assets[cid]}'{extra}}}")
js = "/*ASSETS*/const CHARS=[" + ",".join(chars) + "];/*/ASSETS*/"
# 背景は head の /*BG*/ に 書く（ページを かきはじめる まえに 背景と 帯の 色を きめるため）
q = lambda a: "[" + ",".join(f"'{x}'" for x in a) + "]"
bg = f"/*BG*/var BGS={q(bgs)},BGC={q(bgc)},BGT={q(bgt)},BGCT={q(bgct)};/*/BG*/"

html = (ROOT / "index.html").read_text(encoding="utf-8")
html, n = re.subn(r"/\*ASSETS\*/.*?/\*/ASSETS\*/", lambda m: js, html, flags=re.S)
assert n == 1, "marker not found"
html, n = re.subn(r"/\*BG\*/.*?/\*/BG\*/", lambda m: bg, html, flags=re.S)
assert n == 1, "BG marker not found"
(ROOT / "index.html").write_text(html, encoding="utf-8")
print(len(html), "bytes html;", sum(f.stat().st_size for f in IMG.glob("*")), "bytes in img/")
