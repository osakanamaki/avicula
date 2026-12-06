# 開発用リンクを削除する。
# link-dev.ps1 が作った「avicula-フォルダ名」のリンク（ジャンクション）だけを削除し、リポジトリ内のファイルは消さない。

$ErrorActionPreference = "Stop"

$scriptFolder = Join-Path $PSScriptRoot "..\script"
if (-not (Test-Path $scriptFolder)) {
	Write-Host "script フォルダがありません: $scriptFolder"
	exit 0
}
$aviutlScriptFolder = Join-Path $env:ProgramData "aviutl2\Script"

foreach ($sourceFolder in Get-ChildItem $scriptFolder -Directory) {
	$linkPath = Join-Path $aviutlScriptFolder "avicula-$($sourceFolder.Name)"

	if (-not (Test-Path $linkPath)) {
		Write-Host "リンクはありません: $linkPath"
		continue
	}

	$existing = Get-Item $linkPath -Force
	if ($existing.LinkType -ne "Junction") {
		throw "リンクではないため削除しません: $linkPath"
	}

	# Directory.Delete を非再帰で呼ぶと、ジャンクション自体だけが消える。
	[System.IO.Directory]::Delete($linkPath, $false)
	Write-Host "リンクを削除しました: $linkPath"
}
