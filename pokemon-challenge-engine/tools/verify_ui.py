"""Vérification native Qt et captures, sans ROM ni profil utilisateur.

Exécuter depuis la racine : python -m tools.verify_ui
Les données du parcours sont isolées dans un répertoire temporaire.
"""

import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QScrollArea

from app.core.catalog import Catalog
from app.main import PROJECT_DIR, application_icon
from app.ui.main_window import MainWindow
from app.ui.monotype_wheel import MonotypeDialog
from app.ui.theme import STYLESHEET


def main() -> None:
    parser = argparse.ArgumentParser(description="Vérification Qt sans données de jeu")
    parser.add_argument("--offscreen", action="store_true")
    parser.add_argument("--entrypoint", action="store_true")
    parser.add_argument("--output", type=Path, default=PROJECT_DIR / "docs" / "screenshots")
    args = parser.parse_args()
    if args.entrypoint:
        verify_entrypoint()
        return
    if args.offscreen:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication([])
    font_dir = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for name in ("segoeui.ttf", "segoeuib.ttf", "seguisb.ttf", "seguisym.ttf"):
        font = font_dir / name
        if font.exists():
            QFontDatabase.addApplicationFont(str(font))
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLESHEET)
    app.setWindowIcon(application_icon())
    captures = args.output.resolve()
    captures.mkdir(parents=True, exist_ok=True)
    catalog = Catalog.load(PROJECT_DIR / "data")
    dimensions = {}
    from app.core.challenge_engine import ChallengeEngine
    with tempfile.TemporaryDirectory(prefix="pce-ui-") as temporary:
        window = MainWindow(catalog, Path(temporary))
        challenge = ChallengeEngine(catalog).generate("white", "custom",
            {"nuzlocke": "required", "permanent_death": "required", "monotype": "required"}, 0, 482193)
        profile = window.profiles.create("Nuzlocke Monotype", challenge)
        classic = window.runs.create("Blanc — Classique", "white")
        adventure = window.runs.create("Blanc — Monotype", "white", challenge=challenge, profile_id=profile.id)
        window.refresh_home()
        window.show()

        def capture(name: str) -> None:
            QTest.qWait(80)
            page = window.pages.currentWidget()
            for scroll in page.findChildren(QScrollArea):
                if scroll.isVisible():
                    assert scroll.horizontalScrollBar().maximum() == 0, name
            assert window.grab().save(str(captures / f"{name}.png"))
            dimensions[name] = [window.width(), window.height()]

        try:
            for width, height in ((1060, 640), (1366, 768), (1920, 1080)):
                window.resize(width, height)
                suffix = f"{width}x{height}"
                window.navigate(0)
                capture(f"accueil-{suffix}")
                window.new_run(game_id="white")
                capture(f"nouvelle-partie-{suffix}")
                window.new_run(game_id="platinum")
                capture(f"nouvelle-partie-gen4-{suffix}")
                window.navigate(6)
                capture(f"mes-parties-{suffix}")
                window.navigate(3)
                capture(f"challenges-{suffix}")
                window.open_profile(profile)
                for step, name in enumerate(("jeu", "regles", "options", "resume", "enregistrer")):
                    window.challenge_page.go_to_step(step)
                    assert window.challenge_page.steps.currentIndex() == step
                    capture(f"challenge-{name}-{suffix}")
                window.navigate(2)
                capture(f"regles-{suffix}")
                window.navigate(4)
                for tab, name in enumerate(("bibliotheque", "melonds", "donnees", "avances")):
                    window.settings_page.sections.setCurrentIndex(tab)
                    capture(f"parametres-{name}-{suffix}")
                mode = window._ensure_game_mode()
                for run, name in ((classic, "classique"), (adventure, "challenge")):
                    assert mode.bind_requested_run(run)
                    assert mode.persistent_run.run_id == run.run_id
                    mode.set_run_notice("Aperçu de validation · aucune ROM lancée.")
                    window.nav_buttons[6].setChecked(True)
                    window.pages.setCurrentWidget(mode)
                    capture(f"jeu-{name}-{suffix}")
                window.navigate(6)
            dialog = MonotypeDialog(catalog.types, 482193, parent=window)
            dialog.animation_duration_ms = 120
            dialog.show()
            QTest.mouseClick(dialog.roll_button, Qt.MouseButton.LeftButton)
            QTest.qWait(250)
            assert dialog.configuration()["type_id"] == dialog.wheel.pointer_type_id()
            assert dialog.grab().save(str(captures / "monotype.png"))
            dialog.accept()
        finally:
            window.close()
            app.processEvents()
    result = {"resultat": "OK", "plateforme": app.platformName(), "dimensions": dimensions,
              "limite": "Données synthétiques, rendu UI uniquement. Aucune ROM ni image de jeu réelle dans ces captures."}
    (captures / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))


def verify_entrypoint() -> None:
    """Exécute app.main sur données isolées, sans parcourir les disques utilisateur."""
    import app.main as application
    import logging

    original_show = MainWindow.show
    original_project = application.PROJECT_DIR
    opened: list[bool] = []

    def show_and_close(window: MainWindow) -> None:
        original_show(window)
        opened.append(window.isVisible())
        def close_after_setup():
            window.close()
            if window.isVisible():
                QTimer.singleShot(200, close_after_setup)
        QTimer.singleShot(500, close_after_setup)

    MainWindow.show = show_and_close
    sys.argv = sys.argv[:1]
    with tempfile.TemporaryDirectory(prefix="pce-entrypoint-") as temporary:
        try:
            application.PROJECT_DIR = Path(temporary)
            shutil.copytree(original_project / "data", application.PROJECT_DIR / "data")
            sys.argv = sys.argv[:1] + ["--data-dir", str(Path(temporary) / "personal"), "--library-dir", str(Path(temporary) / "library")]
            code = application.main()
            assert code == 0 and opened == [True]
            print("Point d'entrée app.main : fenêtre Windows affichée, boucle Qt exécutée, fermeture propre (code 0), données isolées.")
        finally:
            logging.shutdown()
            MainWindow.show = original_show
            application.PROJECT_DIR = original_project


if __name__ == "__main__":
    main()
