# 開発

AviUtl2 のスクリプトはビルド不要です。所定のフォルダに置けば、AviUtl2 に読み込まれます。

## フォルダ構成

| パス | 内容 |
| --- | --- |
| `script/<識別子>/` | 配布物1つ分のスクリプトと `package.toml`。フォルダ名（英語）が機能の識別子 |
| `tests/` | [🐠ピルリナ](https://github.com/osakanamaki/aviutl2-pyrrhulina) で AviUtl2 を起動して確かめるテスト |
| `tests/scripts/` | テスト専用のスクリプト（配布しない） |
| `tools/` | 開発用の補助スクリプト |
| `.mcp.json` | AI に描画を確かめさせる MCP サーバーの設定 |
| `.claude/skills/` | MCP サーバーの使い方を AI に伝える skill（ピルリナが書き出す） |
| `_site/` | 配布サイト（`task site` が作る。Git 管理外） |

## スクリプトの足し方

1. `script/` の下に、英語の識別子のフォルダ（例：`random_dice`）を作る。
2. 配布するスクリプトを置く。ファイル名は、AviUtl2 のメニューに出る名前（日本語でよい）。
3. `package.toml` を置く。

   ```toml
   name = "表示名"
   version = "0.1.0"
   summary = "配布ページに出す一言の説明。"
   usage = ["配布ページに出す使い方（1行ずつ）。"]
   ```

   配布ページの説明はシンプルにします。`summary` は一言、`usage` は 3 項目まで（超えると `task site` が止まります）。
   細かい注意は書かず、スクリプトの項目の説明に任せます。
   機能を足したときも、その説明を `summary` や `usage` に書き足しません。
   細かい仕様や経緯は、GitHub の Issue や Pull Request に残します。

4. `tests/test_<識別子>.py` にテストを書く。
5. README の「スクリプト」の表に足す。
6. `.mcp.json` に `--script` を足す（`avicula-<識別子>=${CLAUDE_PROJECT_DIR:-.}/script/<識別子>`）。足し忘れは `task test` が見つける。

複数のスクリプトで処理を共有するときは、`script/<識別子>/shared/` に `.lua` を置き、
各スクリプトの本文に写します（`shared/` は配布物に入りません）。

1. スクリプトの、項目の定義と説明の下に、次の印の行を置く。

   ```lua
   -- ▼ここから下は tools/embed-shared.py が shared/<ファイル名>.lua から写す。手で書き換えない。
   ```

2. `.lua` を書き換えたら、写し直す。

   ```powershell
   uv run task embed
   ```

写し忘れは、`task check` と `task test` が見つけます。
`require` で読む形にしないのは、Script フォルダのパスに Shift_JIS で書けない文字があると、
AviUtl2 の Lua がモジュールを見つけられないためです。

配布物は `<識別子>-v<版>.au2pkg.zip` になり、AviUtl2 の `Script\Aviculaスクリプト群\` に入ります。
版を上げるときは `package.toml` の `version` だけを書き換えます。

## 初回セットアップ

1. VS Code でこのフォルダを開き、推奨拡張機能（Lua、EditorConfig）を入れる。
2. 依存を入れる。

   ```powershell
   uv sync
   ```

3. 開発用リンクを作成する。

   ```powershell
   pwsh tools/link-dev.ps1
   ```

   `script/` の各フォルダが、`C:\ProgramData\aviutl2\Script\avicula-<識別子>` として見えるようになります。
   解除するときは `pwsh tools/unlink-dev.ps1` を実行します（リポジトリのファイルは消えません）。

## 検査

```powershell
uv run task check
```

```powershell
uv run task test
```

`task test` は、pytest-xdist で 4 つ並列に実行します（AviUtl2 はウィンドウを隠して起動します）。

配布物を入れた状態でも確かめるときは、配布サイトを作ってから、zip を指定します。

```powershell
uv run task site
```

```powershell
uv run pytest tests --package _site/<識別子>-v<版>.au2pkg.zip
```

## AI に描画を確かめさせる（MCP）

Claude Code をこのフォルダで開くと、[ピルリナの MCP サーバー](https://github.com/osakanamaki/aviutl2-pyrrhulina/blob/main/docs/mcp.md) を使えます。
AI が、スクリプトを検証用の AviUtl2 で描き、画像とログを見ながら直せます。普段使っている AviUtl2 には触れません。

- 初めて開いたときは、Claude Code が `.mcp.json` のサーバーを使うかを確認するので、承認する。
- サーバーは `uv sync` で入る版で動く。
- 基準画像との比較は `task test` で行うので、MCP の基準画像（`--baselines`）は使わない。

ピルリナを更新したら、skill を書き出し直します。

```powershell
uv run aviutl2-pyrrhulina-mcp --write-skill .claude/skills
```

AviUtl2 を更新したら、プレビューと出力が同じ画像になるかを確かめます。

```powershell
uv run aviutl2-pyrrhulina-mcp --self-check
```

## 公開

`main` に入ると、GitHub Actions（`.github/workflows/pages.yml`）が配布サイトを作り、GitHub Pages に公開します。
AviUtl2 を使うテストは Actions では回せないので、`main` に入れる前に手元で通してください。
