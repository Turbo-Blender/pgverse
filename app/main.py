"""Okno główne PGVerse — PySide6, w pełni lokalne."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app import __version__
from app.store import answer, clear, data_dir, import_tree, search, stats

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

    def __init__(self, root: Path | None = None, files: set[Path] | None = None) -> None:
        super().__init__()
        self.root = root
        self.files = files

    def run(self) -> None:
        try:
            if self.files is not None:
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
        subtitle = QLabel("lokalny korepetytor  ·  SQLite  ·  bez chmury")
        subtitle.setObjectName("muted")
        header.addWidget(title)
        header.addWidget(subtitle, alignment=Qt.AlignmentFlag.AlignBottom)
        header.addStretch(1)
        layout.addLayout(header)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self.tabs.addTab(self._build_chat(), "Rozmowa")
        self.tabs.addTab(self._build_base(), "Baza wiedzy")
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
            "Pytania są wyszukiwane w lokalnej bazie SQLite (FTS5). "
            "Odpowiedź składa się z fragmentów Twoich plików — "
            "nic nie jest wysyłane do Cohere, Neo4j ani Hugging Face.\n\n"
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
            ("Indeksuj rag_codes", self._import_default),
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
            "Baza to plik SQLite w katalogu danych. Wyszukiwanie używa FTS5 "
            "(lokalny zamiennik embeddingów Cohere i grafu Neo4j). "
            "Obsługiwane rozszerzenia: .txt, .md, .csv."
        )
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addStretch(1)
        return page

    def _refresh_stats(self) -> None:
        info = stats()
        self.stats_label.setText(
            f"Dokumenty w bazie: {info['documents']}\nPlik: {info['database']}"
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

    def _import_default(self) -> None:
        root = Path(__file__).resolve().parent.parent / "rag_codes"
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
    {root / "rag_codes"}     teksty przedmiotów (korpus RAG)
    {root / "charts"}        skrypty i przykłady wykresów
    {root / "schematics"}    skrypty analizy schematów
    {root / "ocr"}           skrypty OCR (wymagają własnych, lokalnych modeli)

Zamienniki usług, które wcześniej były w chmurze
    Neo4j Aura          →  SQLite + FTS5  (data/knowledge.sqlite)
    embeddingi Cohere   →  ranking BM25 w SQLite
    Bielik (Hugging Face) →  składanie odpowiedzi z pobranych fragmentów
    Google Drive        →  pliki w repozytorium i import z dysku

Starsze skrypty (bielik_app.py, integrated_rag_app.py, DataBaseApp.py)
nadal leżą w katalogu głównym jako archiwum. Punkt wejścia tej wersji
to python -m app.main.
"""
        )
        layout.addWidget(text)
        return page


def _import_selected(paths: set[Path]) -> tuple[int, int]:
    """Indeksuje wyłącznie wskazane pliki."""
    if not paths:
        return 0, 0
    from app.store import _title_for, connect

    added = 0
    skipped = 0
    conn = connect()
    try:
        existing = {row[0] for row in conn.execute("SELECT path FROM documents")}
        for path in paths:
            key = str(path)
            if key in existing or path.suffix.lower() not in {".txt", ".md", ".csv"}:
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
            conn.execute(
                "INSERT INTO documents(title, body, path) VALUES (?, ?, ?)",
                (_title_for(path), compact[:8000], key),
            )
            added += 1
        conn.commit()
    finally:
        conn.close()
    return added, skipped


def main() -> None:
    application = QApplication([])
    application.setStyleSheet(STYLESHEET)
    window = MainWindow()
    window.show()
    raise SystemExit(application.exec())


if __name__ == "__main__":
    main()
