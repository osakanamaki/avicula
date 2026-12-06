from pathlib import Path

import pytest
from aviutl2_pyrrhulina.package import InstallStep, Package

REPOSITORY = Path(__file__).parent.parent
SCRIPT = REPOSITORY / "script"
# テスト専用のスクリプト。
TEST_SCRIPT = REPOSITORY / "tests" / "scripts"

# tools/build-site.py が作る .au2pkg.zip を、手で入れるときと同じ場所（Script/Avicula）に置く手順。
INSTALL_STEPS = [
    InstallStep("download"),
    InstallStep("extract"),
    InstallStep("copy", from_="{tmp}/Script/Avicula", to="{scriptsDir}/Avicula"),
]


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--package",
        default=None,
        help="配布物（_site/ の .au2pkg.zip）。指定すると、script/ の代わりに配布物を入れて検査する",
    )


@pytest.fixture(scope="session")
def aviutl2_package(pytestconfig: pytest.Config) -> Package | None:
    archive = pytestconfig.getoption("--package")
    if archive is None:
        return None
    return Package(Path(archive), INSTALL_STEPS)


@pytest.fixture(scope="session")
def aviutl2_scripts(aviutl2_package: Package | None) -> dict[str, Path]:
    scripts = {}
    if TEST_SCRIPT.exists():
        scripts["avicula-test"] = TEST_SCRIPT
    # 配布物で検査するときは、同じ名前のスクリプトが二重にならないよう、script/ は置かない。
    if aviutl2_package is None and SCRIPT.exists():
        # script/ の各フォルダを、AviUtl2 の Script フォルダの下に「avicula-<フォルダ名>」として置く
        # （tools/link-dev.ps1 と同じ名前）。
        for folder in sorted(SCRIPT.iterdir()):
            if folder.is_dir():
                scripts[f"avicula-{folder.name}"] = folder
    return scripts
