"""共有する処理（script/<識別子>/shared/）が、各スクリプトに写されているかを確かめる。

AviUtl2 は使わない。写し忘れたまま配布しないためのテスト。
"""

import subprocess
import sys
from pathlib import Path

REPOSITORY = Path(__file__).parent.parent


def test_embedded() -> None:
    result = subprocess.run(
        [sys.executable, str(REPOSITORY / "tools" / "embed-shared.py"), "--check"],
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout.decode("utf-8", errors="replace")
