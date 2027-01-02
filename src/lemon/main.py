import json
import sys
import os
import winreg
import keyring
import requests
import shutil
from wrapped import *
from getGamesImages import *
from pathlib import Path
from searchGames import scanGames
from gameMonitor import PlaytimeTracker

from PySide6.QtCore import QFile, QFileInfo, QLockFile, Qt, Signal, QThread
from PySide6.QtGui import QPixmap, QMovie
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QLabel,
    QVBoxLayout,
    QInputDialog,
    QDialog,
    QProgressBar,
    QListWidgetItem,
    QListWidget,
    QPushButton,
    QFileDialog,
    QMenu,
    QMessageBox,
    QFileIconProvider,
    QSystemTrayIcon,
    QStyle,
    QWidget,
)

SAVE_DIR = Path(os.getenv("APPDATA", Path.home())) / "Lemon"
SAVE_DIR.mkdir(parents=True, exist_ok=True)

SAVE_FILE = SAVE_DIR / "games.json"
CHECK_INTERVAL = 5
CONFIG_FILE = SAVE_DIR / "config.json"

APP_NAME = "Lemon"

def resourcePath(relativePath):
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / relativePath

    return Path(__file__).resolve().parents[0] / relativePath

class ScanWorker(QThread):
    resultReady = Signal(object)
    failed = Signal(str)

    def __init__(self, deep: bool = False):
        super().__init__()
        self.deep = deep

    def run(self):
        try:
            self.resultReady.emit(scanGames(self.deep))
        except Exception as error:
            self.failed.emit(str(error))

class GameCard(QFrame):
    selectedChanged = Signal(bool)
    deleteRequested = Signal(object)

    def __init__(self, title: str, path: str = ""):
        super().__init__()

        self.appId = None

        self.setObjectName("gameCard")
        self.setFixedSize(160, 235)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setProperty("selected", False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        self.img_label = QLabel()
        self.img_label.setObjectName("gameImage")
        self.img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.img_label.setFixedSize(140, 130)
        self.img_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self.setPath(path)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("gameTitle")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self.checkbox = QCheckBox("Sélectionner")
        self.checkbox.toggled.connect(self._update_style)

        layout.addWidget(self.img_label)
        layout.addWidget(self.title_label)

        self.playtime = 0.0
        self.sessions = []
        self.time_label = QLabel()
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setPlaytime(0)
        layout.addWidget(self.time_label)
        layout.addWidget(
            self.checkbox,
            alignment=Qt.AlignmentFlag.AlignCenter
        )

    def setPath(self, path: str):
        """Enregistre le chemin et affiche l'icône de l'exécutable."""
        self.path = path
        self.setToolTip(path or "Chemin inconnu")

        if path and Path(path).is_file():
            icon = QFileIconProvider().icon(QFileInfo(path))
            pixmap = icon.pixmap(96, 96)

            if not pixmap.isNull():
                self.img_label.setPixmap(pixmap)
                return

        self.img_label.setText("Image")

    def setPlaytime(self, seconds: float):
        self.playtime = seconds
        hours, minutes = divmod(int(seconds) // 60, 60)
        if self.checkbox.isChecked():
            self.time_label.setText(f"{hours} h {minutes:02d} min")

    def enablePlaytime(self):
        self.setPlaytime(self.playtime)

    def disablePlaytime(self):
        self.time_label.setText("")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.checkbox.setChecked(not self.checkbox.isChecked())

        super().mousePressEvent(event)

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        deleteAction = menu.addAction("Supprimer")

        if menu.exec(event.globalPos()) == deleteAction:
            self.deleteRequested.emit(self)

    def _update_style(self, checked: bool):
        self.setProperty("selected", checked)

        self.style().unpolish(self)
        self.style().polish(self)

        self.selectedChanged.emit(checked)

        if checked:
            self.enablePlaytime()
        else:
            self.disablePlaytime()

class LoadingWindow(QDialog):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Chargement")
        self.setFixedSize(300, 120)
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)

        layout = QVBoxLayout(self)

        self.label = QLabel("Chargement en cours...")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)

        layout.addWidget(self.label)
        layout.addWidget(self.progress)

    def setMessage(self, message):
        self.label.setText(message)

    def setProgress(self, value):
        self.progress.setRange(0, 100)
        self.progress.setValue(value)

    def finish(self):
        self.close()


class ScanResultsWindow(QDialog):
    def __init__(self, games=None):
        super().__init__()

        self.setWindowTitle("Résultats du scan")
        self.setFixedSize(450, 500)

        layout = QVBoxLayout(self)

        self.title = QLabel("Jeux détectés")
        self.title.setStyleSheet("font-size: 18px; font-weight: bold;")

        self.description = QLabel(
            "Voici les jeux trouvés sur votre ordinateur."
        )
        self.description.setWordWrap(True)

        self.gameList = QListWidget()

        for game in games or []:
            item = QListWidgetItem(game["name"])
            item.setToolTip(game["path"])
            self.gameList.addItem(item)

        self.deepScanLabel = QLabel(
            "Certains jeux peuvent ne pas avoir été détectés. "
            "Le Deep Scan effectue une recherche plus approfondie."
        )
        self.deepScanLabel.setWordWrap(True)

        self.deepScanButton = QPushButton("Deep Scan")

        layout.addWidget(self.title)
        layout.addWidget(self.description)
        layout.addWidget(self.gameList, 1)
        layout.addWidget(self.deepScanLabel)
        layout.addWidget(self.deepScanButton)

        self.deepScanButton.clicked.connect(self.onDeepScan)

    def getGames(self):
        return [
            self.gameList.item(i).text()
            for i in range(self.gameList.count())
        ]

    def onDeepScan(self):
        self.close()
        startScan(deep=True)

class SettingsWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Paramètre")
        self.resize(300, 100)

        self.launchOnStartupCheckbox = QCheckBox("Lancement au démarrage")
        self.launchOnStartupCheckbox.toggled.connect(self.onCheckboxToggled)
        if launchOnStartup:
            self.launchOnStartupCheckbox.setChecked(True)
        else:
            self.launchOnStartupCheckbox.setChecked(False)

        self.setSteamGridDBApiKeyButton = QPushButton("Set steam grid DB api key")
        self.setSteamGridDBApiKeyButton.clicked.connect(setSteamGridDBApiKey)

        layout = QVBoxLayout(self)
        layout.addWidget(self.launchOnStartupCheckbox)
        layout.addWidget(self.setSteamGridDBApiKeyButton)
        layout.addStretch()

    def onCheckboxToggled(self, coche: bool):
        if coche:
            setStartup(True)
        else:
            setStartup(False)

COLUMNS = 4

cards: list[GameCard] = []

grid = None
loading = None
scanResults = None
worker = None

settings_window = None

launchOnStartup = False
steamGridDBApiKey = None

steamGridDBApiKey = keyring.get_password(APP_NAME, "SteamGridDB")
wrappedBasePath = Path(resourcePath("wrappedBase.html"))

def onCardClicked(card: GameCard, selected: bool):
    # print(f"{card.title_label.text()} : {'Sélectionné' if selected else 'Désélectionné'}")
    saveGames()


def getSelectedCards() -> list[GameCard]:
    return [card for card in cards if card.checkbox.isChecked()]


def getSelectedCardsCount() -> int:
    return len(getSelectedCards())

def loadConfig():
    global launchOnStartup
    if not CONFIG_FILE.exists():
        with open(str(CONFIG_FILE), "w") as f:
            f.write("{}")

        return

    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        launchOnStartup = True if data["launchOnStartup"] else False
    except:
        return

def setConfig(key, value):
    if not CONFIG_FILE.exists():
        with open(str(CONFIG_FILE), "w") as f:
            f.write("{}")

    try:
        data = {}
        with open(str(CONFIG_FILE), "r") as f:
            data = json.load(f)

        with open(str(CONFIG_FILE), "w") as f:
            data[str(key)] = value
            json.dump(data, f)
    except:
        pass

def checkGameData(filePath):
    filePath = Path(filePath)

    if not filePath.exists():
        return []

    try:
        games = json.loads(filePath.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"Invalid game data: {error}")

    if not isinstance(games, list):
        raise ValueError("Game data must be a list")

    updated = False

    for game in games:
        if not isinstance(game, dict):
            continue

        if not isinstance(game.get("name"), str) or not game["name"].strip():
            gamePath = game.get("path", "")
            game["name"] = Path(gamePath).stem if gamePath else "Unknown game"
            updated = True

        defaults = {
            "path": "",
            "selected": False,
            "playtime": 0,
            "sessions": [],
            "appId": None
        }

        for key, defaultValue in defaults.items():
            if key not in game:
                game[key] = defaultValue
                updated = True

        if not isinstance(game["path"], str):
            game["path"] = ""
            updated = True

        if not isinstance(game["selected"], bool):
            game["selected"] = False
            updated = True

        if not isinstance(game["playtime"], (int, float)) or isinstance(game["playtime"], bool):
            game["playtime"] = 0
            updated = True

        if not isinstance(game["sessions"], list):
            game["sessions"] = []
            updated = True

        appId = game["appId"]

        if not isinstance(appId, int) or isinstance(appId, bool) or appId <= 0:
            game["appId"] = getSteamAppId(game["name"])
            updated = True

    if updated:
        tempPath = filePath.with_suffix(".tmp")

        tempPath.write_text(
            json.dumps(games, ensure_ascii=False, indent=4),
            encoding="utf-8"
        )

        tempPath.replace(filePath)

    return games

def loadGames() -> list[dict]:
    if not SAVE_FILE.exists():
        return []

    try:
        data = json.loads(SAVE_FILE.read_text(encoding="utf-8"))
        return [
            {
                "name": g["name"],
                "path": g["path"],
                "selected": g.get("selected", False),
                "playtime": g.get("playtime", 0),
                "sessions": g.get("sessions", []),
                "appId": g.get("appId")
            }
            for g in data
        ]
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Sauvegarde illisible : {error}")
        SAVE_FILE.replace(SAVE_FILE.with_suffix(".json.bak"))
        return []


def saveGames():
    data = [
        {
            "name": card.title_label.text(),
            "path": card.path,
            "selected": card.checkbox.isChecked(),
            "playtime": card.playtime,
            "sessions": card.sessions,
            "appId": card.appId
        }
        for card in cards
    ]
    temp = SAVE_FILE.with_suffix(".tmp")
    temp.write_text(
        json.dumps(data, ensure_ascii=False, indent=4),
        encoding="utf-8"
    )
    temp.replace(SAVE_FILE)


def placeCard(card: GameCard, index: int):
    row, column = divmod(index, COLUMNS)
    grid.addWidget(card, row, column)


def addGameCards(games):
    """Ajoute une carte par jeu (sans doublons), puis sauvegarde."""
    existing = {card.title_label.text().casefold(): card for card in cards}

    for game in games:
        name, path = game["name"], game["path"]
        card = existing.get(name.casefold())

        if card:
            if not card.appId and game.get("appId"):
                card.appId = game["appId"]
            if path:
                card.setPath(path)
            continue

        card = GameCard(name, path)
        card.setPlaytime(game.get("playtime", 0))
        card.sessions = game.get("sessions", [])
        card.checkbox.setChecked(game.get("selected", False))
        if not card.checkbox.isChecked():
            card.disablePlaytime()
        card.selectedChanged.connect(
            lambda selected, c=card: onCardClicked(c, selected)
        )
        card.deleteRequested.connect(removeGameCard)
        card.appId = game.get("appId") or getSteamAppId(name)

        placeCard(card, len(cards))
        cards.append(card)
        existing[name.casefold()] = card

    saveGames()


def removeGameCard(card: GameCard):
    answer = QMessageBox.question(
        card.window(),
        "Supprimer",
        f"Retirer « {card.title_label.text()} » de la liste ?"
    )

    if answer != QMessageBox.StandardButton.Yes:
        return

    cards.remove(card)
    grid.removeWidget(card)
    card.hide()
    card.deleteLater()

    for remaining in cards:
        grid.removeWidget(remaining)
    for index, remaining in enumerate(cards):
        placeCard(remaining, index)

    saveGames()

def onClockClicked():
    output = Path.home() / "Downloads/lemon_wrapped.html"
    shutil.copy(wrappedBasePath, output)
    data = generateAppData(SAVE_FILE, datetime.now().year)
    content = output.read_text(encoding="utf-8")
    content = content.replace("// appData placeholder!!!", data.decode("utf-8"))
    output.write_text(content, encoding="utf-8")

def startScan(deep: bool):
    global loading, worker

    loading = LoadingWindow()
    loading.setMessage(
        "Deep Scan en cours..." if deep else "Recherche des jeux..."
    )
    loading.show()

    worker = ScanWorker(deep)
    worker.resultReady.connect(onScanFinished)
    worker.failed.connect(onScanFailed)
    worker.start()


def onScanClicked():
    startScan(deep=False)


def onScanFailed(message: str):
    global loading

    if loading:
        loading.close()
        loading = None

    QMessageBox.warning(None, "Erreur pendant le scan", message)


def onScanFinished(result):
    """Appelée à la fin du scan et du Deep Scan."""
    global loading, scanResults

    if loading:
        loading.close()
        loading = None

    addGameCards(result)

    scanResults = ScanResultsWindow(result)
    scanResults.show()

def onAddManualClicked():
    path, _ = QFileDialog.getOpenFileName(
        None,
        "Choisir le jeu",
        "",
        "Exécutables (*.exe);;Tous les fichiers (*)"
    )

    if not path:
        return

    text, accepted = QInputDialog.getText(
        None,
        "Ajouter un jeu",
        "Nom du jeu :",
        text=Path(path).stem
    )

    if accepted and text.strip():
        addGameCards([{"name": text.strip(), "path": path}])


def showMainWindow():
    window.showNormal()
    window.raise_()
    window.activateWindow()


def createTrayIcon(app: QApplication) -> QSystemTrayIcon:
    icon = app.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
    tray = QSystemTrayIcon(icon, app)
    tray.setToolTip("Suivi du temps de jeu")

    menu = QMenu()
    menu.addAction("Afficher", showMainWindow)
    menu.addAction("Arrêter", app.quit)
    tray.setContextMenu(menu)
    tray.menu = menu

    def onActivated(reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            showMainWindow()

    tray.activated.connect(onActivated)
    tray.show()
    return tray

def setStartup(enabled: bool):
    key = winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Run",
        0,
        winreg.KEY_SET_VALUE
    )

    if enabled:
        executable = sys.executable
        script = str(Path(__file__).resolve())

        command = f'"{executable}" "{script}"'

        winreg.SetValueEx(
            key, APP_NAME, 0,
            winreg.REG_SZ, command
        )
        setConfig("launchOnStartup", True)
    else:
        try:
            setConfig("launchOnStartup", False)
            winreg.DeleteValue(key, APP_NAME)
        except FileNotFoundError:
            pass

    winreg.CloseKey(key)

def onSettingsClicked():
    global settings_window
    if settings_window is None:
        settings_window = SettingsWindow()
    settings_window.show()
    settings_window.raise_()
    settings_window.activateWindow()

def setSteamGridDBApiKey():
    global steamGridDBApiKey
    text, accepted = QInputDialog.getText(
        None,
        "Set Steam grid DB key",
        "Enter your steam grid DB api key"
    )

    if accepted:
        if text:
            keyring.set_password(APP_NAME, "SteamGridDB", text)
        else:
            keyring.delete_password(APP_NAME, "SteamGridDB")

        steamGridDBApiKey = keyring.get_password(APP_NAME, "SteamGridDB")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    lock = QLockFile(str(SAVE_FILE.with_suffix(".lock")))
    if not lock.tryLock(100):
        QMessageBox.information(
            None, "Déjà lancé",
            "Le programme tourne déjà, regarde dans les icônes cachées."
        )
        sys.exit(0)

    with open(resourcePath("UI/style.qss"), "r", encoding="utf-8") as f:
        app.setStyleSheet(f.read())

    ui_file = QFile(str(resourcePath("UI/main_window.ui")))
    ui_file.open(QFile.OpenModeFlag.ReadOnly)

    loader = QUiLoader()
    window = loader.load(ui_file)

    ui_file.close()

    grid = window.gamesGridLayout #type: ignore
    grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

    loadConfig()
    setAppName(APP_NAME)
    checkGameData(SAVE_FILE)
    addGameCards(loadGames())

    window.btnClock.clicked.connect(onClockClicked) #type: ignore
    window.btnScan.clicked.connect(onScanClicked) #type: ignore
    window.btnAddManual.clicked.connect(onAddManualClicked) #type: ignore
    window.btnSettings.clicked.connect(onSettingsClicked) #type: ignore

    tray = createTrayIcon(app)

    tracker = PlaytimeTracker(cards, saveGames, CHECK_INTERVAL)
    app.aboutToQuit.connect(tracker.stop)
    tracker.start()

    if not QSystemTrayIcon.isSystemTrayAvailable():
        app.setQuitOnLastWindowClosed(True)
        window.show()

    sys.exit(app.exec())