"""テキスト置き換え（script/text_replace/ の2つのフィルタ）を確かめる。

「テキスト置き換え」と「テキスト置き換え（入れ子テキスト）」は、shared/text_replace.lua の処理を共有する
（tools/embed-shared.py が各 .anm2 に写す）。

置き換える画像は、テストの中で単色の四角として作り、描いた結果の色の範囲から、大きさと位置を読む。
証跡のパスが Windows の上限（260 文字）を超えると描画できないため、テスト名とケース id は短くする。
"""

from pathlib import Path

import pytest
from aviutl2_pyrrhulina import Effect, Project, TimelineObject
from aviutl2_pyrrhulina.pytest_plugin import AviUtl2
from PIL import Image, ImageChops

REPLACE = "テキスト置き換え"
NESTED = "テキスト置き換え（入れ子テキスト）"
WIDTH, HEIGHT = 400, 300
# 案内を確かめるときの画面の幅（案内の文が切れないように広くする）。
GUIDE_WIDTH = 800
FONT_SIZE = 40

RED = (255, 0, 0)
BLUE = (0, 0, 255)
GREEN = (0, 255, 0)


@pytest.fixture(scope="module")
def images(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """置き換える画像。red は 30×30、blue は 20×10、big は 100×100（行の高さより大きい）の単色。

    clear は red と同じ大きさの透明な画像（入れ子テキストの形を、画像の色と混ぜずに測る）。
    """
    folder = tmp_path_factory.mktemp("images")
    paths = {
        "red": folder / "red.png",
        "blue": folder / "blue.png",
        "big": folder / "big.png",
        "clear": folder / "clear.png",
    }
    Image.new("RGBA", (30, 30), (*RED, 255)).save(paths["red"])
    Image.new("RGBA", (20, 10), (*BLUE, 255)).save(paths["blue"])
    Image.new("RGBA", (100, 100), (*RED, 255)).save(paths["big"])
    Image.new("RGBA", (30, 30), (0, 0, 0, 0)).save(paths["clear"])
    return paths


def text(body: str, *, align: str = "左寄せ[上]") -> Effect:
    """テキスト。.aup2 では、本文の改行を「\\n」の2文字で書く。"""
    return Effect(
        "テキスト", {"テキスト": body.replace("\n", "\\n"), "サイズ": f"{FONT_SIZE}.00", "文字揃え": align}
    )


def replace(target: str, image: Path | str, *, size: str = "文字の高さに合わせる") -> Effect:
    return Effect(REPLACE, {"置き換える文字列": target, "画像": image, "画像の大きさ": size})


def nested(
    target: str,
    image: Path | str,
    body: str,
    *,
    align: str = "左寄せ[上]",
    x: int = 0,
    y: int = 0,
    zoom: int = 100,
    size: int = 20,
) -> Effect:
    """入れ子テキスト。文字色は緑（本文の白、画像の赤・青と見分ける）。

    .aup2 では、--text@ の項目の改行も「テキスト」と同じく「\\n」の2文字で書く（実機で確認）。
    """
    return Effect(
        NESTED,
        {
            "置き換える文字列": target,
            "画像": image,
            "テキスト": body.replace("\n", "\\n"),
            "サイズ": str(size),
            "文字色": "00ff00",
            "配置位置": align,
            "X": str(x),
            "Y": str(y),
            "拡大率": str(zoom),
        },
    )


def case(*effects: Effect) -> list[Effect]:
    """aviutl2.render_cases() に渡す1ケース。効果の後ろに、標準描画を足す。"""
    return [*effects, Effect("標準描画")]


def is_color(pixel: tuple[int, int, int, int], color: tuple[int, int, int]) -> bool:
    """その色の画素か。拡大した画像の縁は半透明になるので、半分以上見えている画素を数える。"""
    r, g, b, a = pixel
    return a >= 128 and abs(r - color[0]) + abs(g - color[1]) + abs(b - color[2]) <= 64


def color_box(image: Image.Image, color: tuple[int, int, int]) -> tuple[int, int, int, int] | None:
    """その色の画素がある範囲（左, 上, 右, 下。右と下は含まない）。"""
    mask = Image.new("L", image.size, 0)
    pixels = image.load()
    mask_pixels = mask.load()
    for y in range(image.height):
        for x in range(image.width):
            if is_color(pixels[x, y], color):
                mask_pixels[x, y] = 255
    return mask.getbbox()


def color_rows(image: Image.Image, color: tuple[int, int, int], x: int) -> list[int]:
    """列 x で、その色の画素がある行。"""
    return [y for y in range(image.height) if is_color(image.getpixel((x, y)), color)]


def same_image(a: Image.Image, b: Image.Image) -> bool:
    return ImageChops.difference(a, b).getbbox() is None


def test_size(aviutl2: AviUtl2, images: dict[str, Path]) -> None:
    """画像の大きさ：文字の高さに合わせる（縦横比は保つ）と、元の大きさ。"""
    result = aviutl2.render_cases(
        {
            "fit": case(text("赤"), replace("赤", images["red"])),
            "original": case(text("赤"), replace("赤", images["red"], size="元の大きさ")),
            "fit_wide": case(text("青"), replace("青", images["blue"])),
        },
        width=WIDTH,
        height=HEIGHT,
    )

    sizes = {}
    for case_id, color in [("fit", RED), ("original", RED), ("fit_wide", BLUE)]:
        left, top, right, bottom = color_box(result.images[case_id], color)
        sizes[case_id] = (right - left, bottom - top)
    assert sizes == {"fit": (40, 40), "original": (30, 30), "fit_wide": (80, 40)}


def test_tall(aviutl2: AviUtl2, images: dict[str, Path]) -> None:
    """行より背の高い画像（元の大きさ）は切れずに描かれ、文字の行の位置は「テキスト」と同じまま。

    行の高さは 54px なので、100px の画像は行の上下中央から、上下に 23px ずつはみ出す。
    """
    center_x, center_y = WIDTH // 2, HEIGHT // 2
    big = {"size": "元の大きさ"}
    result = aviutl2.render_cases(
        {
            "top": case(text("赤"), replace("赤", images["big"], **big)),
            "middle": case(text("赤", align="中央揃え[中]"), replace("赤", images["big"], **big)),
            "lines": case(text("赤\nあ"), replace("赤", images["big"], **big)),
            "inline": case(text("あ赤い"), replace("赤", images["big"], **big)),
            "plain": case(text("あいう")),
        },
        width=WIDTH,
        height=HEIGHT,
    )

    boxes = {case_id: color_box(result.images[case_id], RED) for case_id in ["top", "middle", "lines"]}
    assert boxes == {
        "top": (center_x, center_y - 23, center_x + 100, center_y + 77),
        "middle": (center_x - 50, center_y - 50, center_x + 50, center_y + 50),
        "lines": (center_x, center_y - 23, center_x + 100, center_y + 77),
    }
    # 先頭の「あ」は、置き換えのない「テキスト」と同じ位置に描かれる。
    first_character = (center_x, center_y - 10, center_x + 30, center_y + 64)
    assert same_image(
        result.images["inline"].crop(first_character), result.images["plain"].crop(first_character)
    )


def test_align(aviutl2: AviUtl2, images: dict[str, Path]) -> None:
    """文字揃えの基準点が、「テキスト」と同じになる。

    本文が画像だけのとき、絵の大きさは「画像の幅 × 1行の高さ（54px）」で、画像（40px）は行の上下中央に来る。
    """
    center_x, center_y = WIDTH // 2, HEIGHT // 2
    result = aviutl2.render_cases(
        {
            "left_top": case(text("赤", align="左寄せ[上]"), replace("赤", images["red"])),
            "center": case(text("赤", align="中央揃え[中]"), replace("赤", images["red"])),
            "right_bottom": case(text("赤", align="右寄せ[下]"), replace("赤", images["red"])),
        },
        width=WIDTH,
        height=HEIGHT,
    )

    boxes = {case_id: color_box(image, RED) for case_id, image in result.images.items()}
    assert boxes == {
        "left_top": (center_x, center_y + 7, center_x + 40, center_y + 47),
        "center": (center_x - 20, center_y - 20, center_x + 20, center_y + 20),
        "right_bottom": (center_x - 40, center_y - 47, center_x, center_y - 7),
    }


def test_lines(aviutl2: AviUtl2, images: dict[str, Path]) -> None:
    """改行した本文では、行ごとに置き換え、行の送りは「テキスト」と同じになる。

    サイズ 40 の「テキスト」の行の送りは 53px（1行の高さ 54px、2行の高さ 107px から）。
    """
    result = aviutl2.render_cases(
        {"lines": case(text("赤\n赤"), replace("赤", images["red"]))},
        width=WIDTH,
        height=HEIGHT,
    )

    rows = color_rows(result.images["lines"], RED, WIDTH // 2 + 20)
    # 赤い画素の並びが途切れたところが、1行目と2行目の境目。
    gaps = [index for index in range(1, len(rows)) if rows[index] != rows[index - 1] + 1]
    assert len(gaps) == 1
    first_top, second_top = rows[0], rows[gaps[0]]
    assert (second_top - first_top, len(rows)) == (53, 80)


def test_inline(aviutl2: AviUtl2, images: dict[str, Path]) -> None:
    """文字の間の置き換え：画像は行の上下中央にそろい、前後の文字も描かれる。"""
    result = aviutl2.render_cases(
        {"inline": case(text("あ赤い"), replace("赤", images["red"]))},
        width=WIDTH,
        height=HEIGHT,
    )

    image = result.images["inline"]
    left, top, right, bottom = color_box(image, RED)
    whole = image.getbbox()
    assert whole is not None
    # 前と後ろに文字がある。
    assert whole[0] < left
    assert whole[2] > right
    # 1行の高さ（54px）の上下中央に、40px の画像。
    assert (top - HEIGHT // 2, bottom - HEIGHT // 2) == (7, 47)


def test_multiple(aviutl2: AviUtl2, images: dict[str, Path]) -> None:
    """フィルタを複数付けると、すべての置き換えが残る。"""
    result = aviutl2.render_cases(
        {
            "two": case(text("赤青"), replace("赤", images["red"]), replace("青", images["blue"])),
            "twenty": case(
                text("赤青"),
                replace("赤", images["red"]),
                replace("青", images["blue"]),
                *[replace(f"未使用{number}", images["red"]) for number in range(18)],
            ),
        },
        width=WIDTH,
        height=HEIGHT,
    )

    found = {
        case_id: (color_box(image, RED) is not None, color_box(image, BLUE) is not None)
        for case_id, image in result.images.items()
    }
    assert found == {"two": (True, True), "twenty": (True, True)}


def test_not_replaced(aviutl2: AviUtl2, images: dict[str, Path]) -> None:
    """置き換える文字列が本文に無い、まだ設定していないときは、元の絵のまま。"""
    result = aviutl2.render_cases(
        {
            "plain": case(text("あいう")),
            "no_match": case(text("あいう"), replace("赤", images["red"])),
            "no_target": case(text("あいう"), replace("", images["red"])),
            "no_image": case(text("あいう"), replace("あ", "")),
        },
        width=WIDTH,
        height=HEIGHT,
    )

    plain = result.images["plain"]
    changed = [case_id for case_id, image in result.images.items() if not same_image(image, plain)]
    assert changed == []


# 異常系。ケース id ごとに、効果の並び。
def error_cases(images: dict[str, Path]) -> dict[str, list[Effect]]:
    return {
        "overlap": [text("攻撃力"), replace("攻撃", images["red"]), replace("攻撃力", images["blue"])],
        "same": [text("赤"), replace("赤", images["red"]), replace("赤", images["blue"])],
        "missing": [text("赤"), replace("赤", images["red"].parent / "missing.png")],
        "vertical": [text("赤", align="縦書 上寄[右]"), replace("赤", images["red"])],
    }


def test_error_hidden(aviutl2: AviUtl2, images: dict[str, Path]) -> None:
    """異常なときは、選択していなければ何もしない（元の絵のまま）。"""
    cases = error_cases(images)
    plain_cases = {f"{case_id}_plain": case(effects[0]) for case_id, effects in cases.items()}
    result = aviutl2.render_cases(
        {**{case_id: case(*effects) for case_id, effects in cases.items()}, **plain_cases},
        width=WIDTH,
        height=HEIGHT,
        allow_log_errors=True,
    )

    changed = [
        case_id
        for case_id in cases
        if not same_image(result.images[case_id], result.images[f"{case_id}_plain"])
    ]
    assert changed == []


@pytest.mark.parametrize("case_id", ["overlap", "same", "missing", "vertical"])
def test_error_guide(aviutl2: AviUtl2, images: dict[str, Path], case_id: str) -> None:
    """異常なときは、選択中なら案内を描く（画像は描かない）。"""
    effects = case(*error_cases(images)[case_id])
    timeline_object = TimelineObject(0, 0, 0, effects)

    result = aviutl2.render(
        Project(GUIDE_WIDTH, HEIGHT, [timeline_object]), [0], selected=timeline_object, allow_log_errors=True
    )

    image = result.images[0]
    assert color_box(image, RED) is None
    assert color_box(image, BLUE) is None
    aviutl2.assert_snapshot(result)


def test_not_text(aviutl2: AviUtl2, images: dict[str, Path]) -> None:
    """テキストオブジェクトでないときは、選択していなければ何もせず、選択中なら案内を描く。"""
    figure = [Effect("図形", {"サイズ": "50"})]
    with_replace = TimelineObject(0, 0, 0, case(*figure, replace("赤", images["red"])))
    without_replace = TimelineObject(0, 0, 0, case(*figure))

    hidden = aviutl2.render(Project(WIDTH, HEIGHT, [with_replace]), [0]).images[0]
    plain = aviutl2.render(Project(WIDTH, HEIGHT, [without_replace]), [0]).images[0]
    guided = aviutl2.render(Project(GUIDE_WIDTH, HEIGHT, [with_replace]), [0], selected=with_replace)

    assert same_image(hidden, plain)
    assert not same_image(guided.images[0], plain)
    aviutl2.assert_snapshot(guided)


def test_speed(aviutl2: AviUtl2, images: dict[str, Path]) -> None:
    """1つのオブジェクトに 20 個付け、そのオブジェクトを 20 個同時に描いても、描けて、速さが分かる。"""
    targets = [f"[{number}]" for number in range(20)]
    body = "\n".join("".join(targets[row * 5 : row * 5 + 5]) for row in range(4))
    effects = [text(body)]
    for number, target in enumerate(targets):
        effects.append(replace(target, images["red"] if number % 2 == 0 else images["blue"]))
    objects = [TimelineObject(layer, 0, 0, case(*effects)) for layer in range(20)]
    plain_objects = [TimelineObject(layer, 0, 0, case(text(body))) for layer in range(20)]

    replaced = aviutl2.render(Project(WIDTH, HEIGHT, objects), [0])
    plain = aviutl2.render(Project(WIDTH, HEIGHT, plain_objects), [0])

    print(f"置き換えあり {replaced.render_ms[0]:.1f}ms、置き換えなし {plain.render_ms[0]:.1f}ms")
    assert color_box(replaced.images[0], RED) is not None
    assert color_box(replaced.images[0], BLUE) is not None


def test_nested_empty(aviutl2: AviUtl2, images: dict[str, Path]) -> None:
    """入れ子テキストの「テキスト」が空なら、「テキスト置き換え」と同じ絵になる。"""
    result = aviutl2.render_cases(
        {
            "plain": case(text("あ赤い"), replace("赤", images["red"])),
            "empty": case(text("あ赤い"), nested("赤", images["red"], "")),
        },
        width=WIDTH,
        height=HEIGHT,
    )

    assert same_image(result.images["plain"], result.images["empty"])


def test_nested_position(aviutl2: AviUtl2, images: dict[str, Path]) -> None:
    """入れ子テキストは、画像の左上を原点に、配置位置の点を「原点＋(X, Y)」に合わせて描く。

    文字の形は、文字を描く箱より少し内側にあるので、位置は「箱がどれだけずれたか」で比べる。
    左寄せ[上]・中央揃え[中]・右寄せ[下] では、箱は「0・半分・全部」ずれる。
    緑の文字が赤い画像に重なると縁の色が混ざるので、形は透明な画像（red と同じ大きさ）の上で測る。
    """
    clear = images["clear"]
    effects = {
        "plain": replace("赤", images["red"]),
        "red_rb": nested("赤", images["red"], "+1", align="右寄せ[下]"),
        "lt": nested("赤", clear, "+1"),
        "cm": nested("赤", clear, "+1", align="中央揃え[中]"),
        "rb": nested("赤", clear, "+1", align="右寄せ[下]"),
        "shift": nested("赤", clear, "+1", x=7, y=5),
        "zoom": nested("赤", clear, "+1", zoom=200),
    }
    result = aviutl2.render_cases(
        {case_id: case(text("赤"), effect) for case_id, effect in effects.items()}, width=WIDTH, height=HEIGHT
    )
    red_box = color_box(result.images["plain"], RED)
    red_left, red_top, _, _ = red_box
    green = {
        case_id: color_box(result.images[case_id], GREEN) for case_id in ("lt", "cm", "rb", "shift", "zoom")
    }
    lt_left, lt_top, lt_right, lt_bottom = green["lt"]

    # 左寄せ[上]：文字の形は、画像の左上の少し右下から始まる。
    assert 0 <= lt_left - red_left < 6
    assert 0 <= lt_top - red_top < 12
    # 右寄せ[下]：文字の形は、画像の左上の少し左上で終わる。
    rb_left, rb_top, rb_right, rb_bottom = green["rb"]
    assert 0 <= red_left - rb_right < 6
    assert 0 <= red_top - rb_bottom < 12
    # 中央揃え[中] は、右寄せ[下] の半分だけずれる。
    cm_left, cm_top, _, _ = green["cm"]
    assert abs((lt_left - cm_left) * 2 - (lt_left - rb_left)) <= 1
    assert abs((lt_top - cm_top) * 2 - (lt_top - rb_top)) <= 1
    # 文字の部分の外（左上）へはみ出しても切れず、画像の位置も変わらない。
    assert (rb_right - rb_left, rb_bottom - rb_top) == (lt_right - lt_left, lt_bottom - lt_top)
    assert color_box(result.images["red_rb"], RED) == red_box
    assert color_box(result.images["red_rb"], GREEN) == green["rb"]
    # X・Y は、その画素数だけずらす。
    assert green["shift"] == (lt_left + 7, lt_top + 5, lt_right + 7, lt_bottom + 5)
    # 拡大率 200 で、約2倍の大きさになる。
    zoom_left, zoom_top, zoom_right, zoom_bottom = green["zoom"]
    assert abs((zoom_right - zoom_left) - (lt_right - lt_left) * 2) <= 3
    assert abs((zoom_bottom - zoom_top) - (lt_bottom - lt_top) * 2) <= 3


def test_nested_lines(aviutl2: AviUtl2, images: dict[str, Path]) -> None:
    """複数行の入れ子テキストは、配置位置の向き（右寄せなら右端）で行をそろえる。"""
    result = aviutl2.render_cases(
        {"right": case(text("赤"), nested("赤", images["red"], "1\n222", align="右寄せ[上]", x=200))},
        width=WIDTH,
        height=HEIGHT,
    )

    image = result.images["right"]
    left, top, right, bottom = color_box(image, GREEN)
    middle = (top + bottom) // 2
    first_line = color_box(image.crop((left, top, right, middle)), GREEN)
    second_line = color_box(image.crop((left, middle, right, bottom)), GREEN)
    assert first_line is not None and second_line is not None
    # 1行目（1文字）は、2行目（3文字）より狭く、右端がそろう。
    assert first_line[2] - first_line[0] < (second_line[2] - second_line[0]) / 2
    assert abs(first_line[2] - second_line[2]) <= 3


def test_nested_mixed(aviutl2: AviUtl2, images: dict[str, Path]) -> None:
    """「テキスト置き換え」と入れ子テキストを混ぜて付けても、どちらが先でも、すべての置き換えが残る。"""
    result = aviutl2.render_cases(
        {
            "plain_first": case(
                text("赤青"), replace("青", images["blue"]), nested("赤", images["red"], "+1")
            ),
            "nested_first": case(
                text("赤青"), nested("赤", images["red"], "+1"), replace("青", images["blue"])
            ),
        },
        width=WIDTH,
        height=HEIGHT,
    )

    for image in result.images.values():
        assert color_box(image, RED) is not None
        assert color_box(image, BLUE) is not None
        assert color_box(image, GREEN) is not None
    assert same_image(result.images["plain_first"], result.images["nested_first"])


def test_nested_look(aviutl2: AviUtl2, images: dict[str, Path]) -> None:
    """見た目：画像（40×40 で描く）の右下の角に、2行の入れ子テキストの右下をそろえて重ねる。

    本文は、白い背景で見えるよう黒にする。
    """
    body = text("あ赤い\n青う", align="中央揃え[中]")
    body.params["文字色"] = "000000"
    effects = case(
        body,
        nested("赤", images["red"], "+1\n+20", align="右寄せ[下]", x=40, y=40),
        replace("青", images["blue"]),
    )
    result = aviutl2.render(Project(WIDTH, HEIGHT, [TimelineObject(0, 0, 0, effects)]), [0])

    assert color_box(result.images[0], GREEN) is not None
    aviutl2.assert_snapshot(result)
