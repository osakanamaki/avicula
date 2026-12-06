# 開発用リンクを作成する。
# リポジトリの script フォルダの下の各フォルダ（random_dice など）を、AviUtl2 の Script フォルダの下に
# 「avicula-フォルダ名」のジャンクション（フォルダの別名）として見せる。テスト（tests/conftest.py）と同じ名前。
# これで、リポジトリ内のファイルを編集するだけで AviUtl2 に反映される。
# ジャンクションは管理者権限なしで作成できる。

$ErrorActionPreference = "Stop"

$scriptFolder = Join-Path $PSScriptRoot "..\script"
if (-not (Test-Path $scriptFolder)) {
	Write-Host "script フォルダがありません: $scriptFolder"
	exit 0
}
$aviutlScriptFolder = Join-Path $env:ProgramData "aviutl2\Script"

if (-not (Test-Path $aviutlScriptFolder)) {
	throw "AviUtl2 の Script フォルダが見つかりません: $aviutlScriptFolder"
}

foreach ($sourceFolder in Get-ChildItem $scriptFolder -Directory) {
	$linkPath = Join-Path $aviutlScriptFolder "avicula-$($sourceFolder.Name)"

	if (Test-Path $linkPath) {
		$existing = Get-Item $linkPath -Force
		if ($existing.LinkType -eq "Junction") {
			Write-Host "既にリンクがあります: $linkPath -> $($existing.Target)"
			continue
		}
		throw "同名のフォルダが既にあります（リンクではありません）: $linkPath"
	}

	New-Item -ItemType Junction -Path $linkPath -Target $sourceFolder.FullName | Out-Null
	Write-Host "リンクを作成しました: $linkPath -> $($sourceFolder.FullName)"
}
