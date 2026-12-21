"""MCP サーバーの設定（.mcp.json）が、script/ のすべてのフォルダを置くかを確かめる。

AviUtl2 は使わない。スクリプトを足したときに、.mcp.json への足し忘れに気づくためのテスト。
"""

import json
from pathlib import Path

REPOSITORY = Path(__file__).parent.parent
# .mcp.json の中で、このリポジトリのフォルダを表す書き方。
PROJECT = "${CLAUDE_PROJECT_DIR:-.}"


def test_scripts() -> None:
    config = json.loads((REPOSITORY / ".mcp.json").read_text(encoding="utf-8"))
    args = config["mcpServers"]["aviutl2-pyrrhulina"]["args"]
    configured = [args[index + 1] for index, arg in enumerate(args) if arg == "--script"]

    # tests/conftest.py と同じ名前で置く。
    expected = [f"avicula-test={PROJECT}/tests/scripts"]
    for folder in (REPOSITORY / "script").iterdir():
        if folder.is_dir():
            expected.append(f"avicula-{folder.name}={PROJECT}/script/{folder.name}")
    assert sorted(configured) == sorted(expected)
