"""移動方法「かんたんサイコロ」（script/random_dice/かんたんサイコロ.tra2）を確かめる。

テスト用の「_試験_値の棒」の値1〜4に「かんたんサイコロ」を付け、描いた棒の高さから値を読む。
証跡のパスが Windows の上限（260 文字）を超えると描画できないため、テスト名は短くする。
"""

from aviutl2_pyrrhulina import Effect, Project, TimelineObject
from aviutl2_pyrrhulina.pytest_plugin import AviUtl2
from PIL import Image

BARS = "_試験_値の棒"
MOVE = "かんたんサイコロ"

# _試験_値の棒 の描き方（棒は 4 本、幅 10px・20px ごと、1 あたり 10px の高さ、全体は 80×200px）。
# 画面の中央に置かれるので、棒 i（0 始まり）の真ん中の列は x = (画面の幅 - 80) / 2 + i * 20 + 5。
WIDTH, HEIGHT = 200, 240
BAR_COUNT = 4
UNIT_HEIGHT = 10


def dice(start: int, end: int, *, middle: int | None = None, low=1, high=6, interval=3, seed=0) -> str:
    """トラックバーの値の書き方。middle は中間点の値（中間点が無いときは None）。

    .aup2 では「点の値,…,移動方法,フラグ|設定値1,設定値2,…」と書く（AviUtl2 で保存した
    「直線移動(時間制御),0|0.15,0.51,0.85,0.12」から）。フラグは加減速などで、ここでは使わないので 0。
    """
    points = [start, end] if middle is None else [start, middle, end]
    return ",".join(f"{point:.2f}" for point in points) + f",{MOVE},0|{low},{high},{interval},{seed}"


def bars(values: list[str], *, last_frame: int, midpoint: int | None = None) -> Project:
    """値1〜4に values を持つ「_試験_値の棒」を、0〜last_frame フレームに置いたプロジェクト。"""
    params = {f"値{number}": value for number, value in enumerate(values, start=1)}
    midpoints = [] if midpoint is None else [midpoint]
    timeline_object = TimelineObject(
        0, 0, last_frame, [Effect(BARS, params), Effect("標準描画")], midpoints=midpoints
    )
    return Project(WIDTH, HEIGHT, [timeline_object])


def read_values(image: Image.Image) -> list[int]:
    """棒の高さから、値1〜4（切り捨てた整数）を読む。"""
    left = (WIDTH - BAR_COUNT * 20) // 2
    values = []
    for bar_index in range(BAR_COUNT):
        x = left + bar_index * 20 + 5
        opaque = sum(1 for y in range(HEIGHT) if image.getpixel((x, y))[3] > 0)
        values.append(opaque // UNIT_HEIGHT)
    return values


def render_values(aviutl2: AviUtl2, project: Project, frames: list[int]) -> dict[int, list[int]]:
    """フレームごとの値1〜4。"""
    result = aviutl2.render(project, frames)
    return {frame: read_values(image) for frame, image in result.images.items()}


def test_stop(aviutl2: AviUtl2) -> None:
    """最後の区間（中間点から終点まで）は、終点の値で止まる。"""
    ends = [4, 5, 6, 1]
    project = bars([dice(0, end, middle=0) for end in ends], last_frame=59, midpoint=30)

    values = render_values(aviutl2, project, list(range(30, 60)))

    assert values == {frame: ends for frame in range(30, 60)}


def test_range(aviutl2: AviUtl2) -> None:
    """ランダムの区間では、出目は最小〜最大の整数で、最小と最大も出る。"""
    project = bars(
        [dice(0, 0, middle=0, interval=1, seed=seed) for seed in range(4)], last_frame=59, midpoint=30
    )

    values = render_values(aviutl2, project, list(range(30)))

    seen = {value for frame_values in values.values() for value in frame_values}
    assert seen == {1, 2, 3, 4, 5, 6}


def test_low_high(aviutl2: AviUtl2) -> None:
    """最小・最大を変えると、出目の範囲が変わる。最小と最大を逆に書いても同じ範囲になる。"""
    project = bars(
        [dice(0, 0, middle=0, low=3, high=5, interval=1), dice(0, 0, middle=0, low=5, high=3, interval=1)],
        last_frame=59,
        midpoint=30,
    )

    values = render_values(aviutl2, project, list(range(30)))

    first = {frame_values[0] for frame_values in values.values()}
    second = {frame_values[1] for frame_values in values.values()}
    assert (first, second) == ({3, 4, 5}, {3, 4, 5})


def test_interval(aviutl2: AviUtl2) -> None:
    """出目は「間隔」のフレームごとに切り替わり、その間は同じ出目が続く。"""
    interval = 5
    project = bars([dice(0, 0, middle=0, interval=interval)] * BAR_COUNT, last_frame=59, midpoint=30)

    values = render_values(aviutl2, project, list(range(30)))

    first_bar = [values[frame][0] for frame in range(30)]
    blocks = [first_bar[start : start + interval] for start in range(0, 30, interval)]
    assert all(len(set(block)) == 1 for block in blocks), first_bar
    assert len({block[0] for block in blocks}) > 1, first_bar


def test_seed(aviutl2: AviUtl2) -> None:
    """同じ乱数の種でも、値1〜4は別の出目の並びになる。種を変えると、並びが変わる。"""
    project = bars(
        [dice(0, 0, middle=0, interval=1)] * 3 + [dice(0, 0, middle=0, interval=1, seed=7)],
        last_frame=59,
        midpoint=30,
    )
    other_seed = bars([dice(0, 0, middle=0, interval=1, seed=7)] * BAR_COUNT, last_frame=59, midpoint=30)

    values = render_values(aviutl2, project, list(range(30)))
    other_values = render_values(aviutl2, other_seed, list(range(30)))

    sequences = [tuple(values[frame][bar] for frame in range(30)) for bar in range(BAR_COUNT)]
    other_sequences = [tuple(other_values[frame][bar] for frame in range(30)) for bar in range(BAR_COUNT)]
    assert len(set(sequences[:3])) == 3
    assert sequences[3] != sequences[0]
    assert other_sequences[0] != sequences[0]


def test_no_midpoint(aviutl2: AviUtl2) -> None:
    """中間点が無いときは、最後まで出目を変え続ける（終点の値では止まらない）。"""
    project = bars([dice(0, 6, interval=1)] * BAR_COUNT, last_frame=29)

    values = render_values(aviutl2, project, list(range(20, 30)))

    first_bar = {values[frame][0] for frame in range(20, 30)}
    assert len(first_bar) > 1
