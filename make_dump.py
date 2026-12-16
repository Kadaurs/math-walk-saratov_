"""
Собирает все текстовые файлы проекта в dumps/project_dump_partN.txt.
Каждая часть — не больше ~40 КБ, но отдельные файлы не разрываются:
если файл не влезает в текущую часть, он целиком переносится в следующую.

Запуск: python make_dump.py
"""
from __future__ import annotations

from pathlib import Path

# Папки, которые не нужно обходить
EXCLUDE_DIRS = {
    ".venv", "venv", "env", "__pycache__", ".git", ".idea",
    "node_modules", ".pytest_cache", "dist", "build", "chroma_db",
    "dumps",
}

# Расширения, которые включаем
INCLUDE_EXTS = {
    ".py", ".html", ".js", ".css", ".txt", ".md",
    ".env", ".json", ".ini", ".toml", ".yml", ".yaml",
}

# Файлы, которые не включаем
EXCLUDE_FILES = {
    "project_dump.txt", "make_dump.py",
    "package-lock.json", "package.json",
}

# Бинарники
EXCLUDE_EXTS = {
    ".db", ".sqlite", ".sqlite3", ".pyc", ".pyo",
    ".png", ".jpg", ".jpeg", ".gif", ".mp3", ".wav",
    ".ico", ".woff", ".woff2", ".ttf",
}

OUT_DIR = Path("dumps")
MAX_PART_BYTES = 40 * 1024  # ~40 КБ на часть
ROOT = Path(__file__).resolve().parent


def _is_inside_root(path: Path) -> bool:
    try:
        path.resolve().relative_to(ROOT)
        return True
    except ValueError:
        return False


def _is_excluded_dir(path: Path) -> bool:
    if not _is_inside_root(path):
        return False
    rel = path.resolve().relative_to(ROOT).as_posix()
    parts = set(rel.split("/"))
    return bool(parts & EXCLUDE_DIRS)


def _is_included_file(path: Path) -> bool:
    if path.name in EXCLUDE_FILES:
        return False
    if path.name == ".env":
        return False
    if path.name.endswith(".env.example"):
        return True
    if path.suffix.lower() in EXCLUDE_EXTS:
        return False
    return path.suffix.lower() in INCLUDE_EXTS


def main() -> None:
    files: list[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(_is_excluded_dir(p) for p in path.parents if p != ROOT):
            continue
        if _is_excluded_dir(path.parent):
            continue
        if _is_included_file(path):
            files.append(path)

    files.sort()

    OUT_DIR.mkdir(exist_ok=True)
    for old in OUT_DIR.glob("project_dump_part*.txt"):
        old.unlink()

    part = 1
    out_path = OUT_DIR / f"project_dump_part{part}.txt"
    out = out_path.open("w", encoding="utf-8")
    size = 0
    included = 0
    part_files: list[str] = []

    def flush_part() -> None:
        nonlocal part, out_path, out, size, part_files
        out.close()
        print(
            f"  {out_path.name}: {len(part_files)} файлов, "
            f"{size / 1024:.1f} КБ"
        )
        part += 1
        out_path = OUT_DIR / f"project_dump_part{part}.txt"
        out = out_path.open("w", encoding="utf-8")
        size = 0
        part_files = []

    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        chunk = f"\n\n===== FILE: {rel} =====\n{text}"
        chunk_bytes = len(chunk.encode("utf-8"))

        # Если файл сам больше лимита — он всё равно пишется целиком
        # в отдельную часть, чтобы не разрывать его.
        if size > 0 and size + chunk_bytes > MAX_PART_BYTES:
            flush_part()

        out.write(chunk)
        size += chunk_bytes
        part_files.append(rel)
        included += 1

    # Закрываем последнюю часть
    if size > 0:
        flush_part()
    else:
        out.close()

    print("\nГотово.")
    print(f"Всего файлов: {included}")
    print(f"Частей: {part}")
    print(f"Папка: {OUT_DIR.resolve()}")


if __name__ == "__main__":
    main()