"""Okno główne PGVerse — PySide6, w pełni lokalne."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QInputDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app import __version__
from app.store import (
    add_document,
    answer,
    clear,
    data_dir,
    import_image_files,
    import_images,
    save_embedding,
    import_tree,
    search,
    similar_images,
    stats,
)

STYLESHEET = """
QMainWindow, QWidget {
    background: #071426;
    color: #e8eef7;
    font-family: "Segoe UI";
    font-size: 14px;
}
QTabWidget::pane {
    border: 0;
    background: #071426;
}
QTabBar::tab {
    background: #0e2744;
    color: #e8eef7;
    padding: 10px 18px;
    margin-right: 4px;
}
QTabBar::tab:selected {
    background: #1f6feb;
}
QTextEdit, QLineEdit {
    background: #10263f;
    color: #e8eef7;
    border: 0;
    padding: 10px;
    selection-background-color: #1f6feb;
}
QPushButton {
    background: #0e2744;
    color: #e8eef7;
    border: 0;
    padding: 8px 14px;
}
QPushButton#ask {
    background: #1f6feb;
    font-weight: 600;
}
QPushButton:hover {
    background: #1f6feb;
}
QLabel#muted {
    color: #9fb0c7;
}
"""


class _ImportJob(QThread):
    progressed = Signal(int, int)
    failed = Signal(str)
    finished_ok = Signal(int, int)

    def __init__(
        self,
        root: Path | None = None,
        files: set[Path] | None = None,
        images: bool = False,
    ) -> None:
        super().__init__()
        self.root = root
        self.files = files
        self.images = images

    def run(self) -> None:
        try:
            if self.images:
                assert self.root is not None
                added, skipped = import_images(
                    self.root,
                    progress=lambda a, s: self.progressed.emit(a, s),
                )
            elif self.files is not None:
                added, skipped = _import_selected(self.files)
            else:
                assert self.root is not None
                added, skipped = import_tree(
                    self.root,
                    progress=lambda a, s: self.progressed.emit(a, s),
                )
        except Exception as exc:  # noqa: BLE001 — komunikat dla użytkownika
            self.failed.emit(str(exc))
            self.finished_ok.emit(0, 0)
            return
        self.finished_ok.emit(added, skipped)


class _ToolJob(QThread):
    """OCR PDF albo analiza schematu, potem dopisanie wyniku do bazy."""

    logged = Signal(str)
    failed = Signal(str)
    finished_ok = Signal(str)

    def __init__(self, kind: str, source: Path, subject: str = "") -> None:
        super().__init__()
        self.kind = kind
        self.source = source
        self.subject = subject

    def run(self) -> None:
        try:
            if self.kind == "pdf":
                message = _scan_pdf(self.source, self.subject, self.logged.emit)
            else:
                message = _analyze_circuit(self.source, self.logged.emit)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))
            return
        self.finished_ok.emit(message)


def _latex_for(image: Path) -> str | None:
    if image.parent.name != "wzory":
        return None
    book = image.parent.parent.parent
    catalog = book / "rezultaty" / "wzory" / "latex_wzory.json"
    if not catalog.is_file():
        return None
    try:
        mapping = json.loads(catalog.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    latex = mapping.get(image.name)
    return latex if isinstance(latex, str) and latex.strip() else None


def _store_formula_embeddings(images: list[Path]) -> int:
    """Wektor wzoru (graf + CLIP, 768) zamiast zwykłego embeddingu obrazka."""
    from rag.formulas import embed_formula

    stored = 0
    for image in images:
        latex = _latex_for(image)
        if not latex:
            continue
        vector = embed_formula(latex)
        if vector is None:
            continue
        if save_embedding(str(image), vector):
            stored += 1
    return stored


def _attach_formula_text(images: list[Path]) -> int:
    """Dla zaznaczonych wzorów dopisuje rozpoznany LaTeX, żeby czat mógł go zacytować."""
    added = 0
    for image in images:
        if image.parent.name != "wzory":
            continue
        latex = _latex_for(image)
        if not latex:
            continue
        if add_document(f"Wzór {image.name}", latex, str(image) + ".latex"):
            added += 1
    return added


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _scan_pdf(pdf: Path, subject: str, log) -> str:
    import subprocess

    script_dir = _repo_root() / "research" / "ocr" / "scalanie_ocr"
    script = script_dir / "mozg_ocr_updated.py"
    output = data_dir() / "ocr" / subject / pdf.stem
    output.mkdir(parents=True, exist_ok=True)
    log(f"OCR: {pdf.name} → {output}")
    completed = subprocess.run(
        [
            sys.executable,
            str(script),
            "--input_pdf",
            str(pdf),
            "--subject",
            subject,
            "--output_dir",
            str(output),
        ],
        cwd=script_dir,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        tail = (completed.stderr or completed.stdout or "OCR zakończone błędem")[-2000:]
        raise RuntimeError(tail)
    log(completed.stdout[-1500:] if completed.stdout else "OCR zakończone.")
    return str(output)


def _analyze_circuit(image: Path, log) -> str:
    schematics_dir = _repo_root() / "research" / "schematics"
    sys.path.insert(0, str(schematics_dir))
    from schematics import SchematicAnalyzer

    results = data_dir() / "schematy" / image.stem
    results.mkdir(parents=True, exist_ok=True)
    log(f"Schemat: {image.name}")
    analyzer = SchematicAnalyzer(
        text_detection_enabled=True,
        preprocess_enabled=True,
        results_folder=str(results),
    )
    code = analyzer.analyze(str(image))
    tex_path = results / "schematic.tex"
    if isinstance(code, str) and code.strip():
        tex_path.write_text(code, encoding="utf-8")
    target = results / image.name
    if image.resolve() != target.resolve():
        target.write_bytes(image.read_bytes())
    import_tree(results)
    import_images(results)
    if tex_path.is_file():
        log(tex_path.read_text(encoding="utf-8")[:4000])
    return f"Schemat zapisany w {results}. Kod CircuiTikZ albo TikZ dopisany do bazy."


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"PGVerse {__version__}")
        self.resize(1100, 720)
        self.setMinimumSize(860, 560)
        self._job: _ImportJob | None = None

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 16, 20, 16)

        header = QHBoxLayout()
        title = QLabel("PGVerse")
        title.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
        subtitle = QLabel("lokalny korepetytor  ·  Neo4j  ·  bez chmury")
        subtitle.setObjectName("muted")
        header.addWidget(title)
        header.addWidget(subtitle, alignment=Qt.AlignmentFlag.AlignBottom)
        header.addStretch(1)
        layout.addLayout(header)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self.tabs.addTab(self._build_chat(), "Rozmowa")
        self.tabs.addTab(self._build_base(), "Baza wiedzy")
        self.tabs.addTab(self._build_work(), "PDF i schematy")
        self.tabs.addTab(self._build_tools(), "Materiały lokalne")
        self._refresh_stats()

    def _build_chat(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.transcript = QTextEdit()
        self.transcript.setReadOnly(True)
        self.transcript.setFont(QFont("Segoe UI", 11))
        self.transcript.setPlainText(
            "Witaj w PGVerse.\n"
            "Pytania są wyszukiwane w lokalnym grafie Neo4j (indeks pełnotekstowy). "
            "Odpowiedź składa się z fragmentów Twoich plików — "
            "nic nie jest wysyłane do zewnętrznego API.\n\n"
            "Najpierw zaimportuj materiały w zakładce „Baza wiedzy”.\n"
        )
        layout.addWidget(self.transcript, 1)

        row = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText("Pytanie do lokalnej bazy")
        self.query.setFont(QFont("Segoe UI", 12))
        self.query.returnPressed.connect(self._ask)
        ask = QPushButton("Zapytaj")
        ask.setObjectName("ask")
        ask.clicked.connect(self._ask)
        row.addWidget(self.query, 1)
        row.addWidget(ask)
        layout.addLayout(row)
        return page

    def _append(self, text: str) -> None:
        self.transcript.append("\n" + text + "\n")
        self.transcript.verticalScrollBar().setValue(self.transcript.verticalScrollBar().maximum())

    def _ask(self) -> None:
        question = self.query.text().strip()
        if not question or (self._job is not None and self._job.isRunning()):
            return
        self.query.clear()
        self._append(f"Ty\n{question}")
        self._append(answer(question, search(question, limit=4)))

    def _build_work(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)

        left = QVBoxLayout()
        left.addWidget(QLabel("PDF-y w folderze aplikacji"))
        self.pdf_list = QListWidget()
        self.pdf_list.setFont(QFont("Segoe UI", 11))
        left.addWidget(self.pdf_list, 1)
        for label, slot in (
            ("Odśwież folder", self._refresh_pdf_list),
            ("Wgraj z komputera", self._upload_pdf),
            ("Uruchom OCR", self._scan_selected_pdf),
            ("Analizuj obwód", self._analyze_circuit),
        ):
            button = QPushButton(label)
            button.clicked.connect(slot)
            left.addWidget(button)
        self.work_log = QLabel("Wrzuć PDF do folderu albo wgraj go z dysku, potem uruchom OCR.")
        self.work_log.setObjectName("muted")
        self.work_log.setWordWrap(True)
        left.addWidget(self.work_log)
        layout.addLayout(left, 1)

        right = QVBoxLayout()
        right.addWidget(QLabel("Po OCR wybierz, co wchodzi do bazy wiedzy"))
        self.galleries = QTabWidget()
        self._lists: dict[str, QListWidget] = {}
        for key, title in (("wzory", "Wzory"), ("tabele", "Tabele"), ("figury", "Zdjęcia")):
            listing = QListWidget()
            listing.setViewMode(QListWidget.ViewMode.IconMode)
            listing.setIconSize(QSize(140, 140))
            listing.setResizeMode(QListWidget.ResizeMode.Adjust)
            listing.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
            listing.setSpacing(10)
            listing.setMovement(QListWidget.Movement.Static)
            self._lists[key] = listing
            self.galleries.addTab(listing, title)
        right.addWidget(self.galleries, 1)
        add = QPushButton("Dodaj zaznaczone do bazy wiedzy")
        add.setObjectName("ask")
        add.clicked.connect(self._add_selected_to_base)
        right.addWidget(add)
        layout.addLayout(right, 2)

        self._ocr_root: Path | None = None
        self._refresh_pdf_list()
        return page

    def _pdf_dir(self) -> Path:
        folder = data_dir() / "pdfs"
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _refresh_pdf_list(self) -> None:
        self.pdf_list.clear()
        for path in sorted(self._pdf_dir().glob("*.pdf")):
            self.pdf_list.addItem(path.name)

    def _upload_pdf(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(self, "Wgraj PDF", "", "PDF (*.pdf)")
        if not chosen:
            return
        source = Path(chosen)
        target = self._pdf_dir() / source.name
        target.write_bytes(source.read_bytes())
        self._refresh_pdf_list()
        matches = self.pdf_list.findItems(target.name, Qt.MatchFlag.MatchExactly)
        if matches:
            self.pdf_list.setCurrentItem(matches[0])

    def _scan_selected_pdf(self) -> None:
        if self._job is not None and self._job.isRunning():
            return
        item = self.pdf_list.currentItem()
        if item is None:
            QMessageBox.information(self, "PDF", "Wybierz plik z listy albo wgraj go z komputera.")
            return
        pdf = self._pdf_dir() / item.text()
        subject, ok = QInputDialog.getText(self, "Przedmiot", "Nazwa przedmiotu:", text=pdf.stem)
        if not ok or not subject.strip():
            return
        self.work_log.setText("Trwa OCR…")
        self._start_tool(_ToolJob("pdf", pdf, subject.strip()))

    def _analyze_circuit(self) -> None:
        if self._job is not None and self._job.isRunning():
            return
        chosen, _ = QFileDialog.getOpenFileName(
            self,
            "Zdjęcie obwodu",
            "",
            "Obrazy (*.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if not chosen:
            return
        self.work_log.setText("Analizuję schemat…")
        self._start_tool(_ToolJob("circuit", Path(chosen)))

    def _start_tool(self, job: _ToolJob) -> None:
        self._job = job
        job.logged.connect(lambda text: self.work_log.setText(text[-500:]))
        job.failed.connect(lambda msg: QMessageBox.critical(self, "PGVerse", msg))
        job.finished_ok.connect(self._tool_done)
        job.start()

    def _tool_done(self, message: str) -> None:
        path = Path(message)
        if path.is_dir():
            self._ocr_root = path
            self._fill_galleries(path)
            self.work_log.setText("OCR gotowe. Zaznacz wzory, tabele i zdjęcia, potem dodaj je do bazy.")
        else:
            self.work_log.setText(message)
        self._refresh_stats()

    def _fill_galleries(self, root: Path) -> None:
        folders = {"wzory": "wzory", "tabele": "tabele", "figury": "figury"}
        for key, listing in self._lists.items():
            listing.clear()
            found = sorted(root.rglob(f"detekcje/{folders[key]}/*"))
            for file in found:
                if file.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
                    continue
                item = QListWidgetItem(QIcon(str(file)), file.name)
                item.setData(Qt.ItemDataRole.UserRole, str(file))
                item.setToolTip(str(file))
                listing.addItem(item)

    def _add_selected_to_base(self) -> None:
        chosen: list[Path] = []
        for listing in self._lists.values():
            for item in listing.selectedItems():
                chosen.append(Path(item.data(Qt.ItemDataRole.UserRole)))
        if not chosen:
            QMessageBox.information(self, "Baza", "Zaznacz miniatury, które mają trafić do bazy.")
            return
        pictures = [path for path in chosen if path.parent.name != "wzory"]
        formulas = [path for path in chosen if path.parent.name == "wzory"]
        images, skipped = import_image_files(pictures)
        formula_vectors = _store_formula_embeddings(formulas)
        notes = _attach_formula_text(formulas)
        self._refresh_stats()
        self.work_log.setText(
            f"Do bazy dodano {images} obrazów, {formula_vectors} embeddingów wzorów ({skipped} pominiętych) i {notes} zapisów LaTeX. "
            "Pytania w zakładce Rozmowa korzystają już z tej bazy."
        )

    def _build_base(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.stats_label = QLabel()
        self.stats_label.setFont(QFont("Segoe UI", 12))
        layout.addWidget(self.stats_label)

        row = QHBoxLayout()
        for label, slot in (
            ("Importuj katalog", self._import_dir),
            ("Importuj pliki", self._import_files),
            ("Indeksuj korpus", self._import_default),
            ("Indeksuj obrazy", self._import_images),
            ("Podobne obrazy", self._find_similar),
            ("Wyczyść bazę", self._clear),
        ):
            button = QPushButton(label)
            button.clicked.connect(slot)
            row.addWidget(button)
        row.addStretch(1)
        layout.addLayout(row)

        self.progress = QLabel("")
        self.progress.setObjectName("muted")
        layout.addWidget(self.progress)

        hint = QLabel(
            "Tekst: węzły :Document w Neo4j (.txt, .md, .csv), indeks pełnotekstowy. "
            "Obrazy i wzory: węzły :Visual, podobieństwo cosine z indeksu wektorowego Neo4j."
        )
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addStretch(1)
        return page

    def _refresh_stats(self) -> None:
        info = stats()
        self.stats_label.setText(
            f"Dokumenty: {info['documents']}    Obrazy: {info['images']}\n"
            f"Plik: {info['database']}"
        )

    def _start_job(self, job: _ImportJob, message: str) -> None:
        if self._job is not None and self._job.isRunning():
            return
        self._job = job
        self.progress.setText(message)
        job.progressed.connect(lambda a, s: self.progress.setText(f"Dodano {a}, pominięto {s}…"))
        job.failed.connect(lambda msg: QMessageBox.critical(self, "Import", msg))
        job.finished_ok.connect(self._finish_import)
        job.start()

    def _import_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Katalog z materiałami")
        if chosen:
            self._start_job(_ImportJob(root=Path(chosen)), f"Indeksowanie {chosen}…")

    def _import_files(self) -> None:
        chosen, _ = QFileDialog.getOpenFileNames(
            self,
            "Pliki tekstowe",
            "",
            "Tekst (*.txt *.md *.csv);;Wszystkie (*.*)",
        )
        if not chosen:
            return
        allowed = {Path(p).resolve() for p in chosen}
        self._start_job(_ImportJob(files=allowed), "Import plików…")

    def _import_images(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Katalog z obrazami")
        if chosen:
            self._start_job(
                _ImportJob(root=Path(chosen), images=True),
                f"Embeddingi obrazów: {chosen}…",
            )

    def _find_similar(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self,
            "Obraz zapytania",
            "",
            "Obrazy (*.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if not chosen:
            return
        hits = similar_images(Path(chosen), limit=5)
        if not hits:
            self.progress.setText("Brak podobnych obrazów w bazie.")
            return
        lines = [f"{item['score']:.3f}  {item['path']}" for item in hits]
        self.progress.setText("Najbliższe obrazy:\n" + "\n".join(lines))

    def _import_default(self) -> None:
        root = Path(__file__).resolve().parent.parent / "corpus"
        if not root.exists():
            QMessageBox.warning(self, "Brak katalogu", f"Nie znaleziono {root}")
            return
        self._start_job(_ImportJob(root=root), f"Indeksowanie {root}…")

    def _finish_import(self, added: int, skipped: int) -> None:
        self.progress.setText(f"Gotowe. Dodano {added}, pominięto {skipped}.")
        self._refresh_stats()

    def _clear(self) -> None:
        answer_box = QMessageBox.question(
            self,
            "Baza",
            "Usunąć wszystkie dokumenty z lokalnej bazy?",
        )
        if answer_box != QMessageBox.StandardButton.Yes:
            return
        clear()
        self._refresh_stats()
        self.progress.setText("Baza wyczyszczona.")

    def _build_tools(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        text = QTextEdit()
        text.setReadOnly(True)
        text.setFont(QFont("Segoe UI", 11))
        root = Path(__file__).resolve().parent.parent
        text.setPlainText(
            f"""Moduły analityczne zostają w repozytorium jako lokalne narzędzia.
Aplikacja ich nie woła przez API i nie pobiera wag z chmury.

Katalog danych aplikacji
    {data_dir()}

Materiały już w repozytorium
    {root / "corpus"}                 teksty przedmiotów
    {root / "research" / "charts"}    skrypty i przykłady wykresów
    {root / "research" / "schematics"} skrypty analizy schematów
    {root / "research" / "ocr"}       skrypty OCR (własne modele)

Baza i embeddingi
    Neo4j               graf :Document / :Visual, fulltext i cosine similarity
    CLIP                lokalny wektor obrazu i tekstu, 768 wymiarów
    podpisy obrazów     →  usunięte; podobieństwo jest cosinusem embeddingów
    Bielik (Hugging Face) →  składanie odpowiedzi z fragmentów tekstu

Punkt wejścia: python -m app.main.
"""
        )
        layout.addWidget(text)
        return page


def _import_selected(paths: set[Path]) -> tuple[int, int]:
    """Indeksuje wyłącznie wskazane pliki."""
    if not paths:
        return 0, 0
    from app.store import _title_for, add_document

    added = 0
    skipped = 0
    for path in paths:
        if path.suffix.lower() not in {".txt", ".md", ".csv"}:
            skipped += 1
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            skipped += 1
            continue
        compact = " ".join(text.split())
        if len(compact) < 40:
            skipped += 1
            continue
        if add_document(_title_for(path), compact[:8000], str(path)):
            added += 1
        else:
            skipped += 1
    return added, skipped


def main() -> None:
    application = QApplication([])
    application.setStyleSheet(STYLESHEET)
    window = MainWindow()
    window.show()
    raise SystemExit(application.exec())


if __name__ == "__main__":
    main()
