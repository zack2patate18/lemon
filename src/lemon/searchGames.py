import os
import re
import string
from ctypes import windll
from difflib import SequenceMatcher
from pathlib import Path

import vdf

STEAM_FOLDER = "steamapps"
EXCLUDED_FOLDERS = {
    name.casefold() for name in [
        "Windows", "Boot", "MinGW", "MSI", "OneDriveTemp", "PerfLogs",
        "Recovery", "tmp", "Tools", "$RECYCLE.BIN"
    ]
}
DEFAULT_LOCATIONS = [
    r"Program Files (x86)\Steam\steamapps",
    r"Program Files\Steam\steamapps",
    r"Steam\steamapps",
    r"SteamLibrary\steamapps",
]
# "Steamworks Common Redistributables" n'est pas un jeu
IGNORED_APP_IDS = {"228980"}


# Programmes qui ne lancent pas le jeu
IGNORED_EXE_WORDS = [
    "unins", "setup", "install", "redist", "crash", "dxsetup", "dotnet",
    "prereq", "easyanticheat", "beservice"
]
IGNORED_EXE_FOLDERS = {"_commonredist", "redist", "redistributables", "directx"}


def normalize(text: str) -> str:
    text = re.sub(r"win64|win32|x64|x86|shipping", "", text.casefold())
    return "".join(c for c in text if c.isalnum())


def findExecutable(folder: Path, gameName: str) -> Path | None:
    targets = [normalize(gameName), normalize(folder.name)]
    best, bestScore = None, None

    for current, folders, files in os.walk(folder):
        folders[:] = [f for f in folders if f.casefold() not in IGNORED_EXE_FOLDERS]

        for file in files:
            exe = Path(current) / file
            lower = exe.stem.casefold()

            if exe.suffix.casefold() != ".exe":
                continue
            if any(word in lower for word in IGNORED_EXE_WORDS):
                continue

            similarity = max(
                SequenceMatcher(None, normalize(exe.stem), target).ratio()
                for target in targets
            )
            try:
                size = exe.stat().st_size
            except OSError:
                continue

            # À nom égal : le moins profond, puis le plus gros
            score = (similarity, -len(exe.relative_to(folder).parts), size)

            if bestScore is None or score > bestScore:
                best, bestScore = exe, score

    return best


def getDrives() -> list[str]:
    drives = []
    bitmask = windll.kernel32.GetLogicalDrives()
    for letter in string.ascii_uppercase:
        if bitmask & 1:
            drives.append(letter)
        bitmask >>= 1

    return drives


def getDriveRoots() -> list[Path]:
    return [Path(f"{drive}:\\") for drive in getDrives()]


def readVdf(file: Path) -> dict:
    try:
        with file.open("r", encoding="utf-8", errors="replace") as f:
            return vdf.load(f)
    except (OSError, SyntaxError, ValueError):
        return {}


def searchDefaultLibraries() -> list[Path]:
    libraries = []

    for root in getDriveRoots():
        for location in DEFAULT_LOCATIONS:
            folder = root.joinpath(*location.split("\\"))
            if folder.is_dir():
                libraries.append(folder)

    # Steam note aussi ses autres bibliothèques dans libraryfolders.vdf
    for library in list(libraries):
        data = readVdf(library / "libraryfolders.vdf")
        entries = data.get("libraryfolders") or data.get("LibraryFolders") or {}

        for key, value in entries.items():
            if not key.isdigit():
                continue

            path = value.get("path") if isinstance(value, dict) else value
            if path and (Path(path) / STEAM_FOLDER).is_dir():
                libraries.append(Path(path) / STEAM_FOLDER)

    return libraries


def searchAllLibraries() -> list[Path]:
    libraries = []

    for root in getDriveRoots():
        # os.walk ignore les dossiers inaccessibles
        for current, folders, _ in os.walk(root):
            for name in list(folders):
                if name.casefold() == STEAM_FOLDER:
                    libraries.append(Path(current) / name)
                    folders.remove(name)
                elif name.casefold() in EXCLUDED_FOLDERS:
                    folders.remove(name)

    return libraries


def getInstalledGames(library: Path) -> list[dict]:
    games = []

    for manifest in library.glob("appmanifest_*.acf"):
        data = readVdf(manifest).get("AppState", {})
        name = data.get("name")
        folder = data.get("installdir")

        if not name or not folder or data.get("appid") in IGNORED_APP_IDS:
            continue

        path = library / "common" / folder
        if path.is_dir():
            exe = findExecutable(path, name)
            games.append({"name": name, "path": str(exe or path)})

    return games


def scanGames(deep: bool = False) -> list[dict]:
    libraries = searchDefaultLibraries()

    if deep:
        libraries += searchAllLibraries()

    games = {}
    for library in libraries:
        for game in getInstalledGames(library):
            games[game["name"].casefold()] = game

    return sorted(games.values(), key=lambda game: game["name"].casefold())


if __name__ == "__main__":
    for game in scanGames():
        print(game["name"], "->", game["path"])