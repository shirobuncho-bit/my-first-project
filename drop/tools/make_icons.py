"""ホーム画面に おく アイコンを つくる。
てるしのくん（drop/assets/icon-terushino-original.png の くらい背景から 切りぬく）を
白ふちつきで、海辺の街の背景（drop/assets/bg-seaside-original.png）の うえに のせる。

    python3 drop/tools/make_icons.py
      → drop/icon-180.png（iPhone）, drop/icon-192.png, drop/icon-512.png（Android）, drop/favicon-32.png
        drop/icon-maskable-512.png（まるく切りぬく Android 用。キャラを すこし小さめに）
"""
from pathlib import Path
from PIL import Image, ImageChops, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / "drop" / "assets"
OUT = ROOT / "drop"


def cut_out(path):
    """くらい背景から キャラを 切りぬく（黄色い ところ＋その なかの 目や口＋まわりの 黒い線）"""
    im = Image.open(path).convert("RGB")
    r, g, b = im.split()
    # 黄色：赤と緑が あかるく、青が ひくい
    yel = ImageChops.multiply(r.point(lambda v: 255 if v > 150 else 0), g.point(lambda v: 255 if v > 120 else 0))
    yel = ImageChops.multiply(yel, b.point(lambda v: 255 if v < 120 else 0))
    yel = yel.filter(ImageFilter.MedianFilter(5))
    # 黄色に かこまれた あな（目・口）を うめる：外がわから ぬりつぶして のこった ところが 中
    w, h = yel.size
    pad = Image.new("L", (w + 2, h + 2), 0)
    pad.paste(yel, (1, 1))
    from PIL import ImageDraw
    ImageDraw.floodfill(pad, (0, 0), 128)
    pad = pad.crop((1, 1, w + 1, h + 1))
    filled = pad.point(lambda v: 0 if v == 128 else 255)
    # まわりの 黒い 線の ぶんだけ ふくらませる
    outline = filled.filter(ImageFilter.MaxFilter(25))
    mask = outline.filter(ImageFilter.GaussianBlur(1.2))
    rgba = im.copy()
    rgba.putalpha(mask)
    return rgba.crop(mask.getbbox())


def sticker(img, border):
    """ゲームと おなじ、ざっくりした 白ふちを つける"""
    w, h = img.size
    pad = border * 2
    canvas = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    canvas.paste(img, (pad, pad), img)
    a = canvas.getchannel("A").point(lambda v: 255 if v > 40 else 0)
    k = border * 2 + 1
    a = a.filter(ImageFilter.MaxFilter(k if k % 2 else k + 1))
    a = a.filter(ImageFilter.GaussianBlur(border * 0.45)).point(lambda v: 255 if v > 110 else 0)
    a = a.filter(ImageFilter.GaussianBlur(1.2))
    white = Image.new("RGBA", canvas.size, (255, 255, 255, 255))
    white.putalpha(a)
    white.alpha_composite(canvas)
    return white.crop(white.getchannel("A").getbbox())


def build(chara, bg, scale, S=1024):
    icon = bg.convert("RGBA")
    th = int(S * scale)
    cw = int(chara.width * th / chara.height)
    if cw > int(S * scale):
        cw = int(S * scale)
        th = int(chara.height * cw / chara.width)
    c = chara.resize((cw, th), Image.LANCZOS)
    sh = Image.new("RGBA", c.size, (0, 0, 0, 0))
    sh.putalpha(c.getchannel("A").point(lambda v: v * 0.35))
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    x, y = (S - cw) // 2, (S - th) // 2 + int(S * 0.01)
    icon.alpha_composite(sh, (x + 10, y + 18))
    icon.alpha_composite(c, (x, y))
    return icon.convert("RGB")


def main():
    S = 1024
    chara = sticker(cut_out(A / "icon-terushino-original.png"), 26)
    bg = Image.open(A / "bg-seaside-original.png").convert("RGB")
    # 背景：海と灯台が はいる 右よりを 正方形に きりとる
    bw, bh = bg.size
    side = bh
    left = int(bw * 0.38)
    bg = bg.crop((left, 0, left + side, side)).resize((S, S), Image.LANCZOS)
    # ふつうの アイコン：キャラを 大きく（角まるの 四角で 切られる ぶんだけ よゆう）
    icon = build(chara, bg, 0.97, S)
    for n in (512, 192, 180):
        icon.resize((n, n), Image.LANCZOS).save(OUT / f"icon-{n}.png", optimize=True)
    icon.resize((32, 32), Image.LANCZOS).save(OUT / "favicon-32.png", optimize=True)
    # まるく 切りぬかれる Android 用：まんなかの 8わりに おさめる
    build(chara, bg, 0.80, S).resize((512, 512), Image.LANCZOS).save(OUT / "icon-maskable-512.png", optimize=True)
    print("ok")


if __name__ == "__main__":
    main()
