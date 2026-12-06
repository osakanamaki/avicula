"""GitHub Pages で公開する配布サイトを _site/ に作る。

使い方:
    uv run python tools/build-site.py

script/ の下のフォルダ1つを、1つの配布物にする。フォルダ名（英語）が機能の識別子で、
フォルダの中の package.toml に、表示名・版・説明・使い方（MAX_USAGE_LINES 項目まで）を書く。
フォルダの中の icon.svg は、配布ページで説明の横に出すアイコン（zip には入れない）。

作るもの:
    _site/index.html                     配布物の一覧と、入れ方・使い方
    _site/<フォルダ名>-v<版>.au2pkg.zip  パッケージファイル（AviUtl2 のプレビューへドラッグ＆ドロップで入る）
    _site/icons/<フォルダ名>.svg         配布ページのアイコン（icon.svg があるときだけ）

zip の中身:
    package.ini                       パッケージの識別子・名前・情報
    package.txt                       入れるときに表示する文
    Script/Aviculaスクリプト群/<スクリプト>    フォルダの中の package.toml・icon.svg 以外のファイル
    Script/Aviculaスクリプト群/LICENSE.txt     ライセンス
"""

import html
import shutil
import sys
import tomllib
import zipfile
from dataclasses import dataclass
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parent.parent
SCRIPT_DIR = REPOSITORY / "script"
SITE_DIR = REPOSITORY / "_site"

# どの配布物も、AviUtl2 の Script フォルダの下の、このフォルダに入れる。
SCRIPT_FOLDER = "Aviculaスクリプト群"
AUTHOR = "osakanamaki"
REPOSITORY_URL = "https://github.com/osakanamaki/avicula"
NICONI_COMMONS_ID = "nc516522"
NICONI_COMMONS_URL = f"https://commons.nicovideo.jp/works/{NICONI_COMMONS_ID}"
PACKAGE_INFO_FILE = "package.toml"
# 配布ページのアイコン。AviUtl2 には要らないので zip には入れない。
ICON_FILE = "icon.svg"
ICON_DIR_NAME = "icons"
# 配布ページの説明はシンプルにする。使い方は、この数の項目まで。
MAX_USAGE_LINES = 3
# 配布ページのタブに出すアイコン（🐚 を描いた SVG）。
FAVICON_URL = (
    "data:image/svg+xml,"
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'>"
    "<text y='.9em' font-size='90'>🐚</text></svg>"
)

# テキストとして改行をそろえるファイル（AviUtl2 のスクリプト）。それ以外はそのまま入れる。
TEXT_EXTENSIONS = (".anm2", ".obj2", ".cam2", ".scn2", ".tra2", ".lua")


@dataclass(frozen=True)
class Script:
    """script/ の下のフォルダ1つ（配布物1つ）。"""

    folder: Path
    name: str
    version: str
    summary: str
    usage: list[str]

    @property
    def identifier(self) -> str:
        return self.folder.name

    @property
    def archive_name(self) -> str:
        return f"{self.identifier}-v{self.version}.au2pkg.zip"

    @property
    def icon(self) -> Path | None:
        icon_path = self.folder / ICON_FILE
        if icon_path.is_file():
            return icon_path
        return None

    @property
    def icon_url(self) -> str:
        return f"{ICON_DIR_NAME}/{self.identifier}.svg"

    def files(self) -> list[Path]:
        return [
            path
            for path in sorted(self.folder.iterdir())
            if path.is_file() and path.name not in (PACKAGE_INFO_FILE, ICON_FILE)
        ]


def load_script(folder: Path) -> Script:
    with (folder / PACKAGE_INFO_FILE).open("rb") as file:
        info = tomllib.load(file)
    if len(info["usage"]) > MAX_USAGE_LINES:
        raise ValueError(
            f"{folder.name}/{PACKAGE_INFO_FILE} の usage は {MAX_USAGE_LINES} 項目までにしてください"
            f"（今は {len(info['usage'])} 項目）。"
        )
    return Script(
        folder=folder,
        name=info["name"],
        version=info["version"],
        summary=info["summary"],
        usage=list(info["usage"]),
    )


def load_scripts() -> list[Script]:
    if not SCRIPT_DIR.exists():
        return []
    folders = [folder for folder in sorted(SCRIPT_DIR.iterdir()) if folder.is_dir()]
    return [load_script(folder) for folder in folders]


def to_crlf(text: str) -> bytes:
    """改行を CRLF にそろえて UTF-8 にする。

    取り出した環境（Windows の CRLF、GitHub Actions の Linux の LF）で中身が変わらないようにする。
    """
    return text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")


def package_ini(script: Script) -> str:
    # uninstallSubFolderFile は付けない。Script/Aviculaスクリプト群 はほかの配布物と共有するので、
    # アンインストールでフォルダの中を全て消すと、ほかの配布物まで消えてしまう。
    return (
        "[package]\n"
        f"id=avicula-{script.identifier}\n"
        f"name={script.name}\n"
        f"information={script.name} v{script.version} by {AUTHOR}\n"
    )


def package_txt(script: Script) -> str:
    return f"{script.name} v{script.version}\n\n{script.summary}\n\n使い方: {REPOSITORY_URL}\n"


def build_archive(script: Script) -> Path:
    archive_path = SITE_DIR / script.archive_name
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("package.ini", to_crlf(package_ini(script)))
        archive.writestr("package.txt", to_crlf(package_txt(script)))
        for path in script.files():
            destination = f"Script/{SCRIPT_FOLDER}/{path.name}"
            if path.suffix in TEXT_EXTENSIONS:
                archive.writestr(destination, to_crlf(path.read_text(encoding="utf-8")))
            else:
                archive.writestr(destination, path.read_bytes())
        license_text = (REPOSITORY / "LICENSE").read_text(encoding="utf-8")
        archive.writestr(f"Script/{SCRIPT_FOLDER}/LICENSE.txt", to_crlf(license_text))
    return archive_path


def copy_icon(script: Script) -> Path | None:
    if script.icon is None:
        return None
    icon_path = SITE_DIR / script.icon_url
    icon_path.parent.mkdir(exist_ok=True)
    shutil.copyfile(script.icon, icon_path)
    return icon_path


def script_section(script: Script) -> str:
    name = html.escape(script.name)
    archive_name = html.escape(script.archive_name)
    usage_items = "\n".join(f"        <li>{html.escape(line)}</li>" for line in script.usage)
    icon = ""
    if script.icon is not None:
        # アイコンは飾りなので、読み上げでは飛ばす（alt を空にする）。
        icon_url = html.escape(script.icon_url)
        icon = f'    <img class="icon" src="{icon_url}" alt="" width="96" height="96">\n'
    return (
        f'  <section id="{html.escape(script.identifier)}">\n'
        f"{icon}"
        '    <div class="content">\n'
        f"      <h2>{name} <small>v{html.escape(script.version)}</small></h2>\n"
        f"      <p>{html.escape(script.summary)}</p>\n"
        f'      <p><a class="download" href="{archive_name}">{archive_name} をダウンロード</a></p>\n'
        '      <ul class="note">\n'
        f"{usage_items}\n"
        "      </ul>\n"
        "    </div>\n"
        "  </section>\n"
    )


def index_html(scripts: list[Script]) -> str:
    sections = "\n".join(script_section(script) for script in scripts)
    if not scripts:
        sections = "  <p>配布しているスクリプトは、まだありません。</p>\n"
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Avicula</title>
  <link rel="icon" href="{html.escape(FAVICON_URL)}">
  <style>
    :root {{ color-scheme: light dark; }}
    body {{ max-width: 46rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.7;
            font-family: "Yu Gothic UI", "Meiryo", sans-serif; }}
    section {{ display: flex; gap: 1.25rem; align-items: flex-start;
               border-top: 1px solid #8884; padding-top: 1rem; margin-top: 1.5rem; }}
    section .icon {{ flex: none; width: 96px; height: 96px; margin-top: 0.75rem; }}
    section .content {{ flex: 1; min-width: 0; }}
    section h2 {{ margin-top: 0.5rem; }}
    footer {{ margin-top: 3rem; padding: 1rem 0 2rem; border-top: 1px solid #8884;
              font-size: 0.9rem; opacity: 0.8; }}
    @media (max-width: 30rem) {{
      section {{ gap: 0.75rem; }}
      section .icon {{ width: 64px; height: 64px; }}
    }}
    small {{ font-weight: normal; opacity: 0.7; }}
    code {{ background: #8882; padding: 0 0.25rem; border-radius: 0.25rem; }}
    a.download {{ font-weight: bold; }}
    /* 補足の文（使い方・ニコニ・コモンズの案内）は、小さく薄くして主張を控えめにする。 */
    .note {{ font-size: 0.9rem; opacity: 0.75; }}
  </style>
</head>
<body>
  <h1>🐚 Avicula</h1>
  <p>AviUtl2 の小さなスクリプト集です。</p>
  <p class="note">ニコニ・コモンズの作品 ID は <a href="{NICONI_COMMONS_URL}">{NICONI_COMMONS_ID}</a> です。
     動画などで使ったときは、親作品に登録していただけるとうれしいです（必須ではありません）。</p>

  <h2>入れ方</h2>
  <ol>
    <li>使いたいスクリプトの <code>.au2pkg.zip</code> をダウンロードします。</li>
    <li>展開せずに、AviUtl2 のプレビュー画面にドラッグ＆ドロップします。</li>
  </ol>
  <p>手で入れるときは、zip の中の <code>Script\\{SCRIPT_FOLDER}</code> の中のファイルを、
     AviUtl2 の Script フォルダの下の <code>{SCRIPT_FOLDER}</code> フォルダ
     （例：<code>C:\\ProgramData\\aviutl2\\Script\\{SCRIPT_FOLDER}</code>）に置きます。</p>

{sections}
  <footer>
    <p><a href="{REPOSITORY_URL}">ソースコード（GitHub）</a> ・ MIT License</p>
  </footer>
</body>
</html>
"""


def main() -> int:
    scripts = load_scripts()
    if SITE_DIR.exists():
        shutil.rmtree(SITE_DIR)
    SITE_DIR.mkdir()
    for script in scripts:
        archive_path = build_archive(script)
        print(archive_path.relative_to(REPOSITORY).as_posix())
        icon_path = copy_icon(script)
        if icon_path is not None:
            print(icon_path.relative_to(REPOSITORY).as_posix())
    (SITE_DIR / "index.html").write_text(index_html(scripts), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
