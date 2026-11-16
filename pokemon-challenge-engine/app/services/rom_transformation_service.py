"""Reproducible, external ZX transformations; input files are never tool outputs.

The adapter calls ZX's explicit-seed Java API, not its seed-less CLI. A successful
transformation proves a structurally reread ROM, not playability in the emulator.
"""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time
from uuid import uuid4

from app.models.run import utc_now
from app.services.config_service import _invalid_constant, _strict_pairs
from app.services.discovery_safety import file_hash, file_signature, local_path
from app.services.rom_preparation_service import identity


ZX_VERSION = "4.6.1"
ZX_COMMIT = "7f00eb866ed35c8fe3963f078b6a2e0979dc2b8c"
ZX_JAR_SHA256 = "380dc1e6c704a9a4ed8433e8b7892a149390f8912b9107a2a0e7263cfd71c7d8"
ZX_RELEASE = "https://github.com/Ajarmar/universal-pokemon-randomizer-zx/releases/tag/v4.6.1"
LEGACY_CATEGORIES = ("wild", "starters", "trainers", "movesets", "abilities", "field_items", "evolutions", "types")
CATEGORIES = LEGACY_CATEGORIES + ("shop_items", "pickup_items")
LEGACY_ADVANCED_DEFAULTS = {
    "starter_legendaries": True, "starter_mythicals": True,
    "wild_legendaries": False, "trainer_legendaries": False,
    "wild_similar_strength": False, "trainer_similar_strength": False, "evolution_similar_strength": False,
    "evolution_same_type": False, "evolution_three_stages": False, "evolution_force_change": False,
    "movesets_same_type": False, "types_follow_evolutions": False,
    "wild_type_themed": False, "trainer_mode": "random",
}
ADVANCED_DEFAULTS = {
    **LEGACY_ADVANCED_DEFAULTS,
    "starter_similar_strength": False, "wild_mode": "random",
    "evolution_mode": "random", "evolution_fix_impossible": False,
}
ADVANCED_MODES = {
    "trainer_mode": ("random", "distributed", "main_playthrough", "type_themed", "type_themed_elite4_gyms"),
    "wild_mode": ("random", "area_mapping", "global_mapping"),
    "evolution_mode": ("random", "unchanged"),
}
STARTER_ADVANCED_KEYS = frozenset({"starter_legendaries", "starter_mythicals", "starter_similar_strength"})
SUPPORTED_CODES = {"black": "IRBF", "white": "IRAF", "black2": "IREF", "white2": "IRDF"}
SHINY_DENOMINATORS = (4096, 1024, 512, 128, 1)
SHINY_SCOPE = ("Patch expérimental du générateur terrain de Blanc FR révision 0 : herbe normale vérifiée ; "
               "autres catégories non validées. Starters, cadeaux, statiques et œufs non garantis. "
               "Les verrous antishiny sont conservés ; le patch peut affecter d'autres chemins partagés.")
GEN5_TYPES = frozenset({"normal", "fighting", "flying", "poison", "ground", "rock", "bug", "ghost", "steel",
                       "fire", "water", "grass", "electric", "psychic", "ice", "dragon", "dark"})
OWNER = "pokemon-challenge-engine-rom-transformation"
ADAPTER = Path(__file__).resolve().parents[2] / "tools" / "randomizer" / "PceRandomizer.java"


@dataclass(frozen=True)
class RandomizerOptions:
    categories: tuple[str, ...] = ("wild", "starters", "trainers")
    balanced: bool = False
    advanced: dict | None = None
    monotype_starters: dict | None = None
    shiny_denominator: int | None = None

    def __post_init__(self):
        if self.shiny_denominator is not None and (type(self.shiny_denominator) is not int or
                                                 self.shiny_denominator not in SHINY_DENOMINATORS):
            raise ValueError("Taux shiny du générateur terrain non pris en charge.")
        if not isinstance(self.categories, tuple) or not self.categories and self.shiny_denominator is None or \
                any(not isinstance(item, str) or item not in CATEGORIES for item in self.categories) or \
                len(set(self.categories)) != len(self.categories):
            raise ValueError("Choisissez au moins une catégorie Randomizer prise en charge, sans doublon.")
        if type(self.balanced) is not bool:
            raise ValueError("Le réglage d'équilibrage doit être un booléen.")
        if self.balanced and not set(self.categories) & {"wild", "trainers", "evolutions"}:
            raise ValueError("L'équilibrage concerne les rencontres, dresseurs ou évolutions.")
        if self.advanced is not None:
            if not isinstance(self.advanced, dict) or set(self.advanced) not in (
                    set(LEGACY_ADVANCED_DEFAULTS), set(ADVANCED_DEFAULTS)):
                raise ValueError("Paramètres avancés Randomizer incomplets ou inconnus.")
            for key, value in self.advanced.items():
                if key not in ADVANCED_MODES and type(value) is not bool:
                    raise ValueError("Les paramètres avancés Randomizer doivent être booléens.")
                if key in ADVANCED_MODES and value not in ADVANCED_MODES[key]:
                    raise ValueError("Mode des dresseurs inconnu." if key == "trainer_mode" else "Mode Randomizer inconnu.")
            if "wild" in self.categories and self.advanced.get("wild_mode") == "global_mapping" and self.advanced["wild_type_themed"]:
                raise ValueError("Les thèmes par zone sont incompatibles avec une correspondance sauvage globale.")
            if "evolutions" in self.categories and self.advanced.get("evolution_mode") == "unchanged":
                if not self.advanced.get("evolution_fix_impossible"):
                    raise ValueError("Désactivez les évolutions ou activez la correction des évolutions impossibles.")
                if any(self.advanced[key] for key in ("evolution_similar_strength", "evolution_same_type",
                                                    "evolution_three_stages", "evolution_force_change")):
                    raise ValueError("Les restrictions de cibles nécessitent des évolutions randomisées.")
            if self.balanced or "wild" in self.categories and self.advanced["wild_similar_strength"] and self.advanced["wild_type_themed"]:
                raise ValueError("Choisissez des restrictions sauvages compatibles et un équilibrage indépendant.")
        if self.monotype_starters is not None:
            mono = self.monotype_starters
            if not isinstance(mono, dict) or set(mono) != {"type_id", "mode", "prefer_evolutions"} or \
                    not isinstance(mono["type_id"], str) or mono["type_id"] not in GEN5_TYPES or mono["mode"] not in ("soft", "strict", "pure") or \
                    type(mono["prefer_evolutions"]) is not bool or "starters" not in self.categories:
                raise ValueError("Configuration des starters Monotype invalide.")

    def to_dict(self):
        result = {"categories": [item for item in CATEGORIES if item in self.categories], "balanced": self.balanced}
        if self.advanced is not None:
            result["advanced"] = dict(self.advanced)
        if self.monotype_starters is not None:
            result["monotype_starters"] = dict(self.monotype_starters)
        if self.shiny_denominator is not None:
            result["shiny_denominator"] = self.shiny_denominator
        return result

    def adapter_properties(self):
        values = dict(self.advanced or {})
        values.update({"monotype_" + key: value for key, value in (self.monotype_starters or {}).items()})
        return {key: str(value).lower() if type(value) is bool else value for key, value in values.items()}

    def transformation_order(self):
        custom = self.monotype_starters is not None or "starters" in self.categories and self.advanced is not None and \
            (not self.advanced["starter_legendaries"] or not self.advanced["starter_mythicals"] or
             self.advanced.get("starter_similar_strength", False))
        return ["upr-zx-4.6.1"] + (["pce-starters-v1"] if custom else []) + \
            (["pce-shiny-field-v1"] if self.shiny_denominator is not None else [])


@dataclass(frozen=True)
class RomTransformationResult:
    rom_path: Path
    manifest_path: Path
    report_path: Path
    manifest: dict


def _regular(path: Path) -> Path:
    path = local_path(path)
    value = path.stat()
    if not stat.S_ISREG(value.st_mode) or value.st_nlink != 1:
        raise ValueError("Transformation refusée : fichier spécial ou lien partagé.")
    return path


def _write_json(path: Path, data):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def _read_identity(path: Path):
    with _regular(path).open("rb") as handle:
        return identity(handle.read(512))


class RomTransformationService:
    def __init__(self, java_path: str | Path, jar_path: str | Path):
        # Java installations commonly expose a redirecting executable. Resolve
        # that explicit tool selection, while ROM/data paths forbid all links.
        self.java_path = _regular(Path(java_path).resolve(strict=True))
        self.jar_path = _regular(Path(jar_path))

    @classmethod
    def from_local_config(cls, base_dir: Path):
        store = RandomizerToolStore(base_dir)
        if not store.path.exists():
            # A shipped JDK/ZX pair requires no machine-specific paths or writes.
            # Never override an existing explicit configuration, even invalid.
            from app.services.randomizer_tool_discovery_service import RandomizerToolDiscoveryService
            found = RandomizerToolDiscoveryService(base_dir, environment={}).discover()
            if found.verified:
                return cls(found.java_path, found.jar_path)
        data = store.load()
        return cls(data["java_path"], data["jar_path"])

    @staticmethod
    def shiny_rate_support(game_id: str) -> dict:
        if game_id == "white":
            return {"original": True, "custom_denominators": list(SHINY_DENOMINATORS), "reason": SHINY_SCOPE}
        return {"original": game_id in SUPPORTED_CODES, "custom_denominators": [],
                "reason": "Aucun patch ROM du taux shiny n'est validé pour ce jeu. Taux original conservé ; aucune écriture RAM."}

    def validate_tool(self, *, timeout: float = 20) -> str:
        deadline = time.monotonic() + timeout
        if file_hash(_regular(self.jar_path)) != ZX_JAR_SHA256:
            raise ValueError("JAR non reconnu. Sélectionnez PokeRandoZX.jar de la release officielle ZX 4.6.1.")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError("Le délai de vérification des outils est écoulé. Réessayez ou sélectionnez Java directement.")
        completed = self._execute([str(self.java_path), "-version"], cwd=self.jar_path.parent, timeout=remaining)
        version = (completed.stderr or completed.stdout).strip()
        match = re.search(r'version "(\d+)(?:\.(\d+))?', version)
        major = int(match.group(2) or 0) if match and match.group(1) == "1" else int(match.group(1)) if match else 0
        if not version or len(version) > 4096 or major < 11:
            raise ValueError("Impossible de vérifier Java. Un JDK 11 ou supérieur est nécessaire.")
        # Source-file launch needs the compiler implementation, not just a Java runtime.
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError("Le délai de vérification des outils est écoulé. Réessayez ou sélectionnez Java directement.")
        compiler_error = "Impossible de vérifier le compilateur Java (jdk.compiler). Sélectionnez un JDK 11 ou supérieur complet."
        try:
            compiler = self._execute([str(self.java_path), "--describe-module", "jdk.compiler"],
                                     cwd=self.jar_path.parent, timeout=remaining)
        except ValueError as exc:
            raise ValueError(compiler_error) from exc
        if not re.match(r"jdk\.compiler(?:@[^\s]+)?(?:\s|$)", (compiler.stdout or "").strip()):
            raise ValueError(compiler_error)
        return version

    @staticmethod
    def _execute(command: list[str], *, cwd: Path, timeout: float):
        try:
            if getattr(sys, "frozen", False):
                from app.services.external_process import run_external
                result = run_external(command, cwd=cwd, timeout=timeout)
            else:
                result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                                        errors="replace", timeout=timeout, check=False,
                                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("Le Randomizer a dépassé le délai autorisé. La source est conservée.") from exc
        except OSError as exc:
            raise ValueError("Impossible de lancer Java. Vérifiez le JDK sélectionné.") from exc
        if result.returncode:
            if (cwd / "owner.json").is_file():
                with (cwd / "randomizer-process.log").open("x", encoding="utf-8") as handle:
                    handle.write((result.stderr or result.stdout)[-16384:])
            # Do not present an untrusted external stack trace as a UI error.
            raise ValueError("Le Randomizer a refusé la transformation. Vérifiez Java (JDK 11+), la ROM originale et les paramètres.")
        return result

    @staticmethod
    def _validate_report(path: Path, game_code: str, options: RandomizerOptions) -> dict:
        if _regular(path).stat().st_size > 1024 * 1024:
            raise ValueError("Rapport Randomizer trop volumineux.")
        report = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(report, dict) or report.get("schema_version") not in (1, 2) or report.get("tool_version") != ZX_VERSION or report.get("game_code") != game_code:
            raise ValueError("Identité ou version du rapport Randomizer incorrecte.")
        if options.adapter_properties() and report.get("adapter_options") != options.adapter_properties():
            raise ValueError("Le rapport ne confirme pas les paramètres avancés demandés.")
        categories = report.get("categories", {})
        if not isinstance(categories, dict):
            raise ValueError("Catégories du rapport invalides.")
        for name in CATEGORIES:
            if name not in LEGACY_CATEGORIES and name not in categories and name not in options.categories and report["schema_version"] == 1:
                continue  # Historical reports predate the additional item categories.
            pair = categories.get(name, {})
            if not isinstance(pair, dict) or any(not isinstance(pair.get(key), str) or len(pair[key]) != 64 or
                   any(char not in "0123456789abcdef" for char in pair[key]) for key in ("before", "after")):
                raise ValueError("Empreinte de catégorie Randomizer incorrecte.")
            if name in options.categories and pair["before"] == pair["after"]:
                raise ValueError(f"La catégorie demandée n'a pas changé : {name}.")
            if name not in options.categories and pair["before"] != pair["after"]:
                raise ValueError(f"Une catégorie non sélectionnée a changé : {name}.")
        rows = report.get("pokemon")
        if not isinstance(rows, list) or not 649 <= len(rows) <= 1024:
            raise ValueError("La table des types effectifs est incomplète.")
        seen = set()
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError("Entrée de table effective invalide.")
            species, form, types = row.get("species_id"), row.get("form"), row.get("types")
            if type(species) is not int or not 1 <= species <= 649 or type(form) is not int or not 0 <= form <= 31 or \
                    (species, form) in seen or not isinstance(types, list) or not 1 <= len(types) <= 2 or \
                    any(not isinstance(value, str) or value not in GEN5_TYPES for value in types) or len(set(types)) != len(types):
                raise ValueError("Table des types effectifs invalide ou ambiguë.")
            seen.add((species, form))
            evolutions = row.get("evolutions")
            if not isinstance(evolutions, list) or any(type(item) is not int or not 1 <= item <= 649 for item in evolutions):
                raise ValueError("Table des évolutions effectives invalide.")
            if "identity_evolutions" in row:
                individuals = row["identity_evolutions"]
                if not isinstance(individuals, list) or any(type(item) is not int or item not in evolutions for item in individuals):
                    raise ValueError("Évolutions d'identité incohérentes avec les données de la ROM.")
            if "evolution_conditions" in row:
                conditions = row["evolution_conditions"]
                if not isinstance(conditions, list) or len(conditions) > 7:
                    raise ValueError("Conditions d'évolution invalides.")
                for condition in conditions:
                    if not isinstance(condition, dict) or set(condition) != {"species_id", "form", "method", "parameter"} or \
                            type(condition["species_id"]) is not int or not 1 <= condition["species_id"] <= 649 or \
                            type(condition["form"]) is not int or not 0 <= condition["form"] <= 31 or \
                            not isinstance(condition["method"], str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{0,63}", condition["method"]) or \
                            type(condition["parameter"]) is not int or not 0 <= condition["parameter"] <= 65535:
                        raise ValueError("Condition d'évolution mal formée.")
                if [condition["species_id"] for condition in conditions] != evolutions:
                    raise ValueError("Conditions incohérentes avec les cibles d'évolution.")
        if any((species, 0) not in seen for species in range(1, 650)):
            raise ValueError("Des espèces manquent dans la table des types effectifs.")
        if options.monotype_starters is not None:
            from app.core.monotype import matches_type
            starters = report.get("starters")
            effective = {(row["species_id"], row["form"]): row["types"] for row in rows}
            mono = options.monotype_starters
            if not isinstance(starters, list) or len(starters) != 3 or \
                    any(type(item) is not int or not 1 <= item <= 649 for item in starters) or len(set(starters)) != 3 or \
                    any(not matches_type(effective[item, 0], mono["type_id"], mono["mode"]) for item in starters):
                raise ValueError("Les trois starters relus ne respectent pas le Monotype demandé.")
        return report

    def transform(self, source: str | Path, destination_directory: str | Path, *, game_id: str,
                  seed: int, options: RandomizerOptions) -> RomTransformationResult:
        if type(seed) is not int or not 0 <= seed <= 2**63 - 1:
            raise ValueError("La seed doit être un entier compris entre 0 et 9223372036854775807.")
        if not isinstance(options, RandomizerOptions):
            raise ValueError("Paramètres Randomizer invalides.")
        # Snapshot caller-owned dictionaries before validating and running tools.
        options = RandomizerOptions(options.categories, options.balanced,
                                    dict(options.advanced) if options.advanced is not None else None,
                                    dict(options.monotype_starters) if options.monotype_starters is not None else None,
                                    options.shiny_denominator)
        if options.shiny_denominator is not None and game_id != "white":
            raise ValueError("Le patch shiny expérimental est limité à Blanc FR révision 0.")
        source = _regular(Path(source))
        destination = local_path(destination_directory)
        if destination.exists() or not destination.parent.is_dir() or source.is_relative_to(destination):
            raise ValueError("Choisissez un nouveau dossier de transformation dans un dossier existant.")
        found = _read_identity(source)
        if source.suffix.lower() != ".nds" or game_id not in SUPPORTED_CODES or found != (game_id, SUPPORTED_CODES[game_id], "FR", 0):
            raise ValueError("Seules les ROM originales Gen V françaises révision 0 sont prises en charge par cet adaptateur.")
        java_version = self.validate_tool()
        source_signature, source_hash = file_signature(source), file_hash(source)
        if file_signature(source) != source_signature:
            raise ValueError("La ROM source a changé pendant sa vérification.")
        staging = local_path(destination.parent / (".pce-transform-" + uuid4().hex))
        staging.mkdir()
        _write_json(staging / "owner.json", {"owner": OWNER, "destination": destination.name})
        try:
            working = staging / "source.nds"
            with source.open("rb") as reader, working.open("xb") as writer:
                shutil.copyfileobj(reader, writer, 1024 * 1024)
                writer.flush()
                os.fsync(writer.fileno())
            if file_signature(source) != source_signature or file_hash(working) != source_hash:
                raise ValueError("La ROM source a changé pendant la copie.")
            adapter = staging / "PceRandomizer.java"
            with _regular(ADAPTER).open("rb") as reader, adapter.open("xb") as writer:
                shutil.copyfileobj(reader, writer)
            # ZX puts extracted NitroFS files beside its JAR, independently of
            # cwd. A private verified JAR prevents two runs (or two app windows)
            # from sharing/deleting tmp_source and corrupting each other's ROM.
            private_jar = staging / "PokeRandoZX.jar"
            with _regular(self.jar_path).open("rb") as reader, private_jar.open("xb") as writer:
                shutil.copyfileobj(reader, writer)
            if file_hash(private_jar) != ZX_JAR_SHA256:
                raise ValueError("Le JAR a changé pendant sa copie privée.")
            output, report_path = staging / "derived.nds", staging / "report.json"
            extra_args = []
            if options.adapter_properties():
                properties = staging / "adapter.properties"
                with properties.open("x", encoding="ascii") as handle:
                    handle.write("\n".join(f"{key}={value}" for key, value in sorted(options.adapter_properties().items())) + "\n")
                extra_args.append(str(properties))
            self._execute([str(self.java_path), "-Xmx2048M", "-Djava.awt.headless=true", "-cp", str(private_jar),
                           str(adapter), str(working), str(output), str(report_path), str(seed),
                           ",".join(options.to_dict()["categories"]), str(options.balanced).lower(), found[1], *extra_args],
                          cwd=staging, timeout=600)
            if file_signature(source) != source_signature or file_hash(source) != source_hash or \
                    file_hash(working) != source_hash or file_hash(self.jar_path) != ZX_JAR_SHA256 or \
                    file_hash(private_jar) != ZX_JAR_SHA256:
                raise ValueError("L'entrée ou l'outil a changé pendant la transformation ; résultat non publié.")
            if _read_identity(output) != found:
                raise ValueError("La ROM dérivée possède une identité inattendue.")
            report = self._validate_report(report_path, found[1], options)
            shiny_patch = None
            if options.shiny_denominator is not None:
                shiny_patch = self._apply_shiny_patch(output, private_jar, options.shiny_denominator)
                if _read_identity(output) != found:
                    raise ValueError("L'identité de la ROM a changé pendant le patch shiny.")
                if file_signature(source) != source_signature or file_hash(source) != source_hash:
                    raise ValueError("La source a changé pendant le patch shiny ; résultat non publié.")
            output_hash = file_hash(output)
            if source_hash == output_hash:
                raise ValueError("La transformation n'a pas modifié la ROM.")
            # Schema v1 retains validation.lua for existing transformation provenance.
            # No producer is invoked here; "not_tested" makes no live-tracking claim.
            manifest = {"schema_version": 1, "owner": OWNER, "created_at": utc_now(), "game_id": game_id,
                        "game_code": found[1], "region": "FR", "revision": 0,
                        "tool": {"name": "Universal Pokemon Randomizer ZX", "version": ZX_VERSION,
                                 "commit": ZX_COMMIT, "jar_sha256": ZX_JAR_SHA256, "release": ZX_RELEASE,
                                 "adapter_sha256": file_hash(adapter), "java": java_version},
                        "seed": seed, "options": options.to_dict(), "source_sha256": source_hash,
                        "source_size": source.stat().st_size, "output_sha256": output_hash,
                        "output_size": output.stat().st_size, "output_file": "derived.nds",
                        "report_sha256": file_hash(report_path), "settings_string": report.get("settings_string"),
                        "transformation_order": options.transformation_order(),
                        "validation": {"source_unchanged": True, "rom_reloaded_by_tool": True,
                                       "selected_categories_changed": bool(options.categories), "emulator": "not_tested",
                                       "lua": "not_tested", "shiny_rate": "original"}}
            if shiny_patch is not None:
                _write_json(staging / "shiny-patch.json", shiny_patch)
                manifest["shiny_patch_sha256"] = file_hash(staging / "shiny-patch.json")
                manifest["validation"]["shiny_rate"] = "field_generator_experimental"
                manifest["validation"]["shiny_denominator"] = options.shiny_denominator
                manifest["validation"]["shiny_scope"] = SHINY_SCOPE
                manifest["validation"]["rom_reloaded_by_tool_stage"] = "zx_before_field_patch"
            _write_json(staging / "manifest.json", manifest)
            # Remove only our verified working copy; retain derived ROM and provenance.
            _regular(working).unlink()
            _regular(private_jar).unlink()
            if destination.exists():
                raise ValueError("Le dossier de destination vient d'être créé ; aucun remplacement effectué.")
            staging.rename(destination)
            return RomTransformationResult(destination / "derived.nds", destination / "manifest.json",
                                           destination / "report.json", manifest)
        except Exception:
            # Keep recoverable local evidence in the unpublished, explicitly owned
            # staging directory; it is never usable as an adventure automatically.
            try:
                _write_json(staging / "failed.json", {"owner": OWNER, "status": "not_published"})
            except OSError:
                pass  # The primary exception must survive a full disk or lost directory.
            raise

    def _apply_shiny_patch(self, output: Path, jar: Path, denominator: int) -> dict:
        from tools.shiny_field_trial import create_trial
        patched = output.with_name("shiny-derived.nds")
        before = file_hash(_regular(output))
        try:
            evidence = create_trial(output, patched, self.java_path, jar, denominator)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            raise ValueError("Patch shiny refusé : signature Blanc FR0 inconnue, allocation incompatible ou erreur de vérification. "
                             "Aucune ROM n'a été publiée.") from exc
        if evidence.get("source_sha256") != before or file_hash(output) != before or \
                evidence.get("output_sha256") != file_hash(_regular(patched)):
            raise ValueError("Les empreintes du patch shiny ne correspondent pas aux fichiers vérifiés.")
        evidence.update(patch_id="pce-shiny-field-v1", application="applied", status="applied_experimental", scope=SHINY_SCOPE,
                        supported_path="normal_grass_verified", other_categories="not_validated")
        _regular(output).unlink()  # Only this invocation's verified ZX staging output.
        patched.rename(output)
        return evidence


def transformation_options(challenge_snapshot: dict) -> RandomizerOptions | None:
    """Absent means a historical declaration, never an implicit ROM operation."""
    value = challenge_snapshot.get("settings", {}).get("rom_transformation")
    if value is None:
        return None
    if not isinstance(value, dict) or not {"kind", "categories", "balanced"} <= set(value) or \
            set(value) - {"kind", "categories", "balanced", "advanced", "monotype_starters", "shiny_denominator"} or value.get("kind") != "zx" or \
            not isinstance(value.get("categories"), list):
        raise ValueError("Configuration de transformation ROM invalide ou Randomizer inactif.")
    active = challenge_snapshot.get("active_rules", [])
    mono = value.get("monotype_starters")
    options = RandomizerOptions(tuple(value["categories"]), value["balanced"], value.get("advanced"), mono,
                                value.get("shiny_denominator"))
    if options.shiny_denominator is not None and ("shiny_only" not in active or challenge_snapshot.get("game_id") != "white"):
        raise ValueError("Le patch shiny nécessite Shiny Only actif et Blanc FR révision 0.")
    if "randomizer" not in active and (set(options.categories) != ({"starters"} if mono else set()) or
            mono is None and options.shiny_denominator is None or
            options.advanced is not None and any(value != ADVANCED_DEFAULTS[key]
                for key, value in options.advanced.items() if key not in STARTER_ADVANCED_KEYS)):
        raise ValueError("Configuration de transformation ROM invalide ou Randomizer inactif.")
    if mono is not None and ("monotype" not in active or not isinstance(mono, dict) or
            any(mono.get(key) != (challenge_snapshot.get("monotype") or {}).get(key) for key in ("type_id", "mode"))):
        raise ValueError("Les starters doivent correspondre à la règle Monotype active.")
    seed = challenge_snapshot.get("seed")
    if type(seed) is not int or not 0 <= seed <= 2**63 - 1:
        raise ValueError("La seed Randomizer doit être comprise entre 0 et 9223372036854775807.")
    return options


class RandomizerToolStore:
    """Paths local to this PCE installation, never embedded in reusable profiles."""
    def __init__(self, base_dir: Path):
        self.path = local_path(Path(base_dir) / "randomizer.local.json")

    def load(self) -> dict:
        if not self.path.exists():
            raise ValueError("Configurez Java (JDK 11+) et le JAR officiel ZX 4.6.1 avant de créer une ROM Randomizer.")
        if _regular(self.path).stat().st_size > 16384:
            raise ValueError("Configuration Randomizer trop volumineuse.")
        data = json.loads(self.path.read_text(encoding="utf-8"), object_pairs_hook=_strict_pairs, parse_constant=_invalid_constant)
        if not isinstance(data, dict) or set(data) != {"schema_version", "java_path", "jar_path"} or \
                type(data.get("schema_version")) is not int or data["schema_version"] != 1 or \
                any(not isinstance(data.get(key), str) or not data[key].strip() or len(data[key]) > 4096 or "\0" in data[key]
                    for key in ("java_path", "jar_path")):
            raise ValueError("Configuration des outils Randomizer invalide.")
        return data

    def save(self, java_path: str | Path, jar_path: str | Path):
        service = RomTransformationService(java_path, jar_path)
        service.validate_tool()
        if self.path.exists():
            _regular(self.path)
        temporary = local_path(self.path.with_name(".randomizer-config-" + uuid4().hex + ".local.json"))
        try:
            _write_json(temporary, {"schema_version": 1, "java_path": str(service.java_path), "jar_path": str(service.jar_path)})
            os.replace(temporary, self.path)
        finally:
            if temporary.exists():
                _regular(temporary).unlink()


def verified_transformation_report(directory: Path, rom: Path, *, game_id: str, rom_sha256: str,
                                   configuration: dict) -> dict:
    """Verify persisted derivation evidence against the actual adventure ROM."""
    directory = local_path(directory)
    manifest_path = _regular(directory / "manifest.json")
    if manifest_path.stat().st_size > 65536:
        raise ValueError("Manifeste Randomizer trop volumineux.")
    data = json.loads(manifest_path.read_text(encoding="utf-8"), object_pairs_hook=_strict_pairs, parse_constant=_invalid_constant)
    options = transformation_options(configuration)
    if options is None or not isinstance(data, dict) or data.get("owner") != OWNER or data.get("schema_version") != 1 or \
            data.get("game_id") != game_id or data.get("game_code") != SUPPORTED_CODES.get(game_id) or \
            data.get("region") != "FR" or data.get("revision") != 0 or data.get("seed") != configuration.get("seed") or \
            data.get("options") != options.to_dict() or data.get("output_file") != "derived.nds" or \
            data.get("transformation_order") != options.transformation_order():
        raise ValueError("La provenance de la ROM dérivée ne correspond pas à cette partie.")
    tool = data.get("tool")
    if not isinstance(tool, dict) or tool.get("version") != ZX_VERSION or tool.get("commit") != ZX_COMMIT or \
            tool.get("jar_sha256") != ZX_JAR_SHA256 or tool.get("adapter_sha256") != file_hash(_regular(directory / "PceRandomizer.java")):
        raise ValueError("La provenance de l'outil Randomizer a changé.")
    if data.get("output_sha256") != rom_sha256 or file_hash(_regular(rom)) != rom_sha256 or \
            data.get("output_size") != rom.stat().st_size or \
            _read_identity(rom) != (game_id, SUPPORTED_CODES[game_id], "FR", 0):
        raise ValueError("La ROM dérivée ne correspond plus à son manifeste.")
    report_path = _regular(directory / "report.json")
    if data.get("report_sha256") != file_hash(report_path):
        raise ValueError("Les données effectives de la ROM dérivée ont changé.")
    if options.shiny_denominator is not None:
        patch_path = _regular(directory / "shiny-patch.json")
        if patch_path.stat().st_size > 16384 or data.get("shiny_patch_sha256") != file_hash(patch_path):
            raise ValueError("La provenance du patch shiny a changé.")
        patch = json.loads(patch_path.read_text(encoding="utf-8"), object_pairs_hook=_strict_pairs, parse_constant=_invalid_constant)
        validation = data.get("validation", {})
        if not isinstance(validation, dict) or validation.get("shiny_rate") != "field_generator_experimental" or \
                type(validation.get("shiny_denominator")) is not int or validation["shiny_denominator"] != options.shiny_denominator:
            raise ValueError("L'état de validation du patch shiny est incohérent.")
        if not isinstance(patch, dict) or patch.get("patch_id") != "pce-shiny-field-v1" or \
                type(patch.get("selector_denominator")) is not int or \
                patch.get("selector_denominator") != options.shiny_denominator or patch.get("output_sha256") != rom_sha256 or \
                patch.get("game_code") != "IRAF" or patch.get("revision") != 0 or patch.get("application") != "applied" or \
                patch.get("source_unchanged") is not True or patch.get("only_declared_spans_changed") is not True or \
                patch.get("shiny_lock_preserved") is not True or patch.get("shiny_predicate_changed") is not False:
            raise ValueError("Le manifeste ne confirme pas le patch shiny demandé.")
    return RomTransformationService._validate_report(report_path, SUPPORTED_CODES[game_id], options)
