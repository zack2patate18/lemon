import json
import sys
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
    QStyle
)

SAVE_FILE = Path(__file__).resolve().parent / "games.json"
CHECK_INTERVAL = 5  # secondes entre deux vérifications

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
        self.time_label.setText(f"{hours} h {minutes:02d} min")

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

class LoadingWindow(QDialog):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Chargement")
        self.setFixedSize(300, 120)
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        # Bloque le reste de l'application pendant le scan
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

COLUMNS = 4

cards: list[GameCard] = []

grid = None
loading = None
scanResults = None
worker = None

def onCardClicked(card: GameCard, selected: bool):
    print(f"{card.title_label.text()} : {'Sélectionné' if selected else 'Désélectionné'}")
    saveGames()


def getSelectedCards() -> list[GameCard]:
    return [card for card in cards if card.checkbox.isChecked()]


def getSelectedCardsCount() -> int:
    return len(getSelectedCards())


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
            }
            for g in data
        ]
    except (OSError, ValueError, KeyError, TypeError) as error:
        # On garde une copie du fichier illisible au lieu de l'écraser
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
            # Met à jour le chemin si le scan en a trouvé un
            if path:
                card.setPath(path)
            continue

        card = GameCard(name, path)
        card.setPlaytime(game.get("playtime", 0))
        card.sessions = game.get("sessions", [])
        # Avant le connect, pour ne pas sauvegarder pendant le chargement
        card.checkbox.setChecked(game.get("selected", False))
        card.selectedChanged.connect(
            lambda selected, c=card: onCardClicked(c, selected)
        )
        card.deleteRequested.connect(removeGameCard)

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

    # Replace les cartes restantes pour ne pas laisser de trou
    for remaining in cards:
        grid.removeWidget(remaining)
    for index, remaining in enumerate(cards):
        placeCard(remaining, index)

    saveGames()


def onClockClicked():
    print("Historique")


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
    tray.menu = menu  # garde le menu en mémoire

    def onActivated(reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            showMainWindow()

    tray.activated.connect(onActivated)
    tray.show()
    return tray


if __name__ == "__main__":
    app = QApplication(sys.argv)
    # Fermer la fenêtre la cache seulement : le suivi continue
    app.setQuitOnLastWindowClosed(False)

    # Empêche de lancer le programme deux fois
    lock = QLockFile(str(SAVE_FILE.with_suffix(".lock")))
    if not lock.tryLock(100):
        QMessageBox.information(
            None, "Déjà lancé",
            "Le programme tourne déjà, regarde dans les icônes cachées."
        )
        sys.exit(0)

    with open("src/lemon/UI/style.qss", "r", encoding="utf-8") as f:
        app.setStyleSheet(f.read())

    ui_file = QFile("src/lemon/UI/main_window.ui")
    ui_file.open(QFile.OpenModeFlag.ReadOnly)

    loader = QUiLoader()
    window = loader.load(ui_file)

    ui_file.close()

    grid = window.gamesGridLayout #type: ignore
    grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

    addGameCards(loadGames())

    window.btnClock.clicked.connect(onClockClicked) #type: ignore
    window.btnScan.clicked.connect(onScanClicked) #type: ignore
    window.btnAddManual.clicked.connect(onAddManualClicked) #type: ignore

    tray = createTrayIcon(app)

    tracker = PlaytimeTracker(cards, saveGames, CHECK_INTERVAL)
    app.aboutToQuit.connect(tracker.stop)
    tracker.start()

    # Sans zone de notification, on affiche directement la fenêtre
    if not QSystemTrayIcon.isSystemTrayAvailable():
        app.setQuitOnLastWindowClosed(True)
        window.show()

    sys.exit(app.exec())