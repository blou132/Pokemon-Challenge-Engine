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
from time import monotonic

from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QScrollArea

from app.core.catalog import Catalog
from app.distribution_check import wait_for_run_card_layout
from app.main import PROJECT_DIR, application_icon
from app.services.save_manager_service import SaveManagerService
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
    checks = {}
    from app.core.challenge_engine import ChallengeEngine
    with tempfile.TemporaryDirectory(prefix="pce-ui-") as temporary:
        window = MainWindow(catalog, Path(temporary))
        challenge = ChallengeEngine(catalog).generate("white", "custom",
            {"nuzlocke": "required", "permanent_death": "required", "monotype": "required"}, 0, 482193)
        profile = window.profiles.create("Nuzlocke Monotype", challenge)
        classic = window.runs.create("Blanc — Classique", "white")
        adventure = window.runs.create("Blanc — Monotype", "white", challenge=challenge, profile_id=profile.id)
        backups = SaveManagerService(Path(temporary) / "backups")
        backup_records = {}
        for index, run in enumerate((classic, adventure)):
            private = window.runs.root / run.run_id / "play-melonds"
            save = private / "saves" / "aventure.sav"
            states = private / "states"
            save.parent.mkdir(parents=True)
            states.mkdir()
            save.write_bytes(f"PCE synthetic battery {index}\n".encode("ascii") * 64)
            (states / "aventure.ml3").write_bytes(b"PCE synthetic state\n" * 32)
            run.save_path = str(save)
            run.launch_profile = {
                "emulator_kind": "melonds", "save_path": str(save),
                "backup_directory": str(backups.root),
                "save_state_directory": str(states), "save_state_stem": "aventure",
            }
            window.runs.save(run)
            backup_records[run.run_id] = backups.backup(save, run.game_id)
        window.refresh_home()
        window.show()

        def capture(name: str, *, buttons=()) -> None:
            QTest.qWait(80)
            page = window.pages.currentWidget()
            scrollbars = []
            for scroll in page.findChildren(QScrollArea):
                if scroll.isVisible():
                    maximum = scroll.horizontalScrollBar().maximum()
                    assert maximum == 0, f"{name}: débordement horizontal"
                    scrollbars.append(maximum)
            for button in buttons:
                assert button.isVisible(), f"{name}: bouton masqué {button.text()}"
                assert button.height() >= button.sizeHint().height(), f"{name}: hauteur de {button.text()}"
                assert button.width() >= button.minimumSizeHint().width(), f"{name}: largeur de {button.text()}"
            assert window.grab().save(str(captures / f"{name}.png"))
            dimensions[name] = [window.width(), window.height()]
            checks[name] = {"scrollbars_horizontales": scrollbars,
                            "boutons_lisibles": [button.text() for button in buttons]}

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
                window.open_runs_library()
                runs = window.runs_page
                assert runs.selected_game_id is None
                assert set(runs.game_cards) == {"diamond", "pearl", "platinum", "heartgold", "soulsilver",
                                               "black", "white", "black2", "white2"}
                assert len(runs.generation_grids[4].cards) == 5
                assert len(runs.generation_grids[5].cards) == 4
                assert not runs.cards and not runs.visible_run_ids
                library_scroll = runs.library_page.findChild(QScrollArea)
                library_scroll.verticalScrollBar().setValue(0)
                capture(f"mes-parties-{suffix}")
                generation_five = runs.generation_grids[5]
                generation_top = generation_five.mapTo(library_scroll.widget(), QPoint(0, 0)).y()
                library_scroll.verticalScrollBar().setValue(max(0, generation_top - 80))
                capture(f"mes-parties-generation-v-{suffix}")
                viewport = library_scroll.viewport()
                for tile in runs.generation_grids[5].cards:
                    geometry = QRect(tile.mapTo(viewport, QPoint(0, 0)), tile.size())
                    assert viewport.rect().contains(geometry), "Les jeux Gen V doivent être entièrement visibles dans leur capture"

                runs.game_cards["white"].click()
                assert runs.selected_game_id == "white"
                assert set(runs.visible_run_ids) == {classic.run_id, adventure.run_id}
                for run in (classic, adventure):
                    wait_for_run_card_layout(app, runs, run.run_id)
                run_buttons = [button for tile in runs.cards
                               for button in (tile.resume_button, tile.details_button, tile.saves_button)]
                capture(f"mes-parties-blanc-{suffix}", buttons=[runs.back_button, runs.new_button, *run_buttons])
                game_scroll = runs.game_page.findChild(QScrollArea)
                game_scroll.verticalScrollBar().setValue(game_scroll.verticalScrollBar().maximum())
                capture(f"mes-parties-blanc-bas-{suffix}", buttons=run_buttons)
                game_scroll.verticalScrollBar().setValue(0)
                runs.search_edit.setText("Aventure introuvable")
                assert not runs.visible_run_ids and not runs.empty_label.isHidden()
                capture(f"mes-parties-recherche-vide-{suffix}", buttons=[runs.back_button, runs.new_button])
                runs.back_button.click()
                runs.game_cards["platinum"].click()
                assert runs.selected_game_id == "platinum"
                assert not runs.visible_run_ids and not runs.empty_label.isHidden()
                capture(f"mes-parties-platine-vide-{suffix}", buttons=[runs.back_button, runs.new_button])

                assert runs.open_game("white")
                active_id = window.runs.active_id
                requested_id = window._requested_run_id
                next(tile for tile in runs.cards if tile.run_id == classic.run_id).saves_button.click()
                inventory = window.adventure_saves_page
                assert inventory is not None and window.pages.currentWidget() is inventory
                assert inventory.run_id == classic.run_id and inventory.game_id == "white"
                assert window.runs.active_id == active_id and window._requested_run_id == requested_id
                assert inventory.backup_table.rowCount() == 1
                assert inventory.backup_table.item(0, 2).text() == backup_records[classic.run_id].filename
                assert inventory.states_table.rowCount() == 10
                assert inventory.states_table.item(3, 1).text() == "Présent"
                inventory_scroll = inventory.findChild(QScrollArea)
                inventory_scroll.verticalScrollBar().setValue(0)
                capture(f"sauvegardes-aventure-{suffix}", buttons=[inventory.back_button, inventory.manage_button])
                for table in (inventory.backup_table, inventory.states_table):
                    assert table.horizontalScrollBar().maximum() == 0, "Inventaire trop large"
                inventory_scroll.verticalScrollBar().setValue(inventory_scroll.verticalScrollBar().maximum())
                capture(f"sauvegardes-aventure-bas-{suffix}", buttons=[inventory.manage_button])
                inventory.back_button.click()
                assert window.pages.currentWidget() is runs and runs.selected_game_id == "white"
                assert set(runs.visible_run_ids) == {classic.run_id, adventure.run_id}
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
            app.processEvents()
            QTest.mouseClick(dialog.roll_button, Qt.MouseButton.LeftButton)
            deadline = monotonic() + 5
            while not dialog.confirm_button.isEnabled() and monotonic() < deadline:
                QTest.qWait(20)
            assert dialog.confirm_button.isEnabled(), "La roue Monotype n'a pas terminé son tirage"
            assert dialog.configuration()["type_id"] == dialog.wheel.pointer_type_id()
            assert dialog.grab().save(str(captures / "monotype.png"))
            dialog.accept()
        finally:
            window.close()
            app.processEvents()
    result = {"resultat": "OK", "plateforme": app.platformName(), "dimensions": dimensions, "controles": checks,
              "limite": "Données synthétiques, rendu UI uniquement. Aucune ROM ni image de jeu réelle dans ces captures."}
    (captures / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"resultat": result["resultat"], "plateforme": app.platformName(),
                      "captures": len(dimensions) + 1, "rapport": str(captures / "verification.json")}))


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
