"""複数のスクリプトで共有する処理（.lua）を、各スクリプトの本文に写す。

使い方:
    uv run python tools/embed-shared.py           写す
    uv run python tools/embed-shared.py --check   写したものが元と同じかだけ確かめる（違えば 1 で終わる）

script/ の下のスクリプト（.anm2 など）のうち、印の行があるものが対象。
印の行より下を、印の行に書いた .lua（スクリプトのフォルダからの相対パス）の中身に置き換える。
印の行より上（項目の定義と説明）は手で書く。

require で読む形にしない理由：AviUtl2 の Lua は package.path を Shift_JIS で持つので、
Script フォルダのパスに Shift_JIS で書けない文字があると、モジュールが見つからない。
"""

import re
import sys
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parent.parent
SCRIPT_DIR = REPOSITORY / "script"

# 印を探すスクリプトの拡張子。
SCRIPT_EXTENSIONS = (".anm2", ".obj2", ".cam2", ".scn2", ".tra2")
MARKER = re.compile(
    r"^-- ▼ここから下は tools/embed-shared\.py が (?P<source>\S+) から写す。手で書き換えない。$"
)


def find_marker(lines: list[str]) -> tuple[int, str] | None:
    """印の行の番号と、写す元のパス。印が無ければ None。"""
    for index, line in enumerate(lines):
        match = MARKER.match(line)
        if match is not None:
            return index, match.group("source")
    return None


def read_text(path: Path) -> str:
    """UTF-8 で読み、改行を LF にそろえる。"""
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def embedded_text(script: Path) -> str | None:
    """印の行より下を写し直した、スクリプトの中身（改行は LF）。印が無ければ None。"""
    lines = read_text(script).split("\n")
    marker = find_marker(lines)
    if marker is None:
        return None
    marker_index, source = marker
    shared = read_text(script.parent / source)
    head = "\n".join(lines[: marker_index + 1])
    return head + "\n" + shared


def main() -> int:
    check_only = "--check" in sys.argv[1:]
    outdated = []
    for script in sorted(SCRIPT_DIR.rglob("*")):
        if script.suffix not in SCRIPT_EXTENSIONS:
            continue
        text = embedded_text(script)
        if text is None:
            continue
        if text == read_text(script):
            continue
        outdated.append(script)
        if not check_only:
            # .gitattributes に合わせ、CRLF で書く。
            script.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    for script in outdated:
        state = "古い" if check_only else "写した"
        print(f"{state}: {script.relative_to(REPOSITORY).as_posix()}")
    if check_only and outdated:
        print("uv run python tools/embed-shared.py で写し直してください。")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
