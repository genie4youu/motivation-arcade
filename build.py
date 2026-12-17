"""지금 쓰는 컴퓨터에서 실행되는 배포 ZIP 을 dist/ 에 만든다."""

from pathlib import Path
import platform
import shutil
import subprocess
import sys

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent
DIST, BUILD = ROOT / "dist", ROOT / "build"
APP = "MotivationArcade"
DATA = ("frames", "fonts", "art/arcade.ico")


def main():
    architecture = platform.machine().lower().replace("amd64", "x64")
    if (sys.platform, architecture) not in {("win32", "x64"), ("darwin", "arm64"), ("darwin", "x86_64")}:
        raise SystemExit("Windows x64 또는 macOS 에서 빌드하세요.")
    system = "windows" if sys.platform == "win32" else "macos"
    options = [] if system == "windows" else [
        "--target-arch", architecture, "--osx-bundle-identifier", "io.github.genie4youu.motivationarcade"]
    BUILD.mkdir(exist_ok=True)
    PyInstaller.__main__.run([
        "--windowed", "--onedir", "--noupx", "--noconfirm", "--name", APP,
        "--icon", str(ROOT / "art" / "arcade.ico"), *options,
        "--distpath", str(DIST), "--workpath", str(BUILD), "--specpath", str(BUILD),
        *(f"--add-data={ROOT / path}:{path if (ROOT / path).is_dir() else Path(path).parent}" for path in DATA),
        str(ROOT / "arcade.pyw"),
    ])
    archive = DIST / f"motivation-arcade-{system}-{architecture}.zip"
    archive.unlink(missing_ok=True)
    if system == "windows":
        shutil.copy2(ROOT / "README.md", DIST / APP)
        shutil.make_archive(str(archive.with_suffix("")), "zip", DIST, APP)
    else:
        # 앱 안의 링크와 서명이 남도록 macOS 도구로 묶는다.
        subprocess.run(["/usr/bin/ditto", "-c", "-k", "--sequesterRsrc", "--keepParent",
                        str(DIST / f"{APP}.app"), str(archive)], check=True)
    print(f"만들었다: {archive}")


if __name__ == "__main__":
    main()
