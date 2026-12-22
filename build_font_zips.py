from pathlib import Path
import argparse
import os
import re
import tempfile
import zipfile


def get_source_files(source_directory):
    files = sorted(
        path for path in source_directory.rglob("*")
        if path.is_file()
    )

    if not files:
        raise ValueError(f"No files found in {source_directory}")

    return files


def archives_equal(path1, path2):
    with zipfile.ZipFile(path1) as archive1:
        with zipfile.ZipFile(path2) as archive2:
            files1 = {
                info.filename: archive1.read(info.filename)
                for info in archive1.infolist()
                if not info.is_dir()
            }

            files2 = {
                info.filename: archive2.read(info.filename)
                for info in archive2.infolist()
                if not info.is_dir()
            }

            return files1 == files2


def update_archive(archive_path, source_directory, files):
    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{archive_path.name}.",
        suffix=".tmp",
        dir=archive_path.parent,
    )
    os.close(file_descriptor)

    try:
        with zipfile.ZipFile(temporary_name, "w", zipfile.ZIP_DEFLATED) as output:
            for source_path in files:
                output.write(
                    source_path,
                    arcname=source_path.relative_to(source_directory),
                )

        if archive_path.is_file() and archives_equal(archive_path, temporary_name):
            return False

        os.replace(temporary_name, archive_path)
        return True

    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)


def main():
    parser = argparse.ArgumentParser(
        description="Build or update font ZIP archives from underscore-prefixed folders."
    )

    parser.add_argument(
        "--font-dir",
        type=Path,
        default=Path("assets/minecraft/font"),
        help=(
            "Directory containing the source folders "
            "(default: assets/minecraft/font)."
        ),
    )

    args = parser.parse_args()
    font_directory = args.font_dir.resolve()

    if not font_directory.is_dir():
        parser.error(f"Font directory does not exist: {font_directory}")

    source_directories = sorted(
        path for path in font_directory.iterdir()
        if path.is_dir() and path.name.startswith("_")
    )

    if not source_directories:
        parser.error(f"No folders starting with '_' found in {font_directory}")

    builds = []

    # Collect and validate all source folders before updating any archive.
    for source_directory in source_directories:
        archive_name = source_directory.name[1:]

        if not archive_name:
            parser.error(f"Invalid source folder name: {source_directory.name!r}")

        if not re.fullmatch(r"[A-Za-z0-9_.-]+", archive_name):
            parser.error(
                f"Invalid source folder name: {source_directory.name!r}. "
                "The part after '_' may contain only letters, numbers, "
                "underscores, dots, and hyphens."
            )

        files = get_source_files(source_directory)
        archive_path = font_directory / f"{archive_name}.zip"

        builds.append((archive_path, source_directory, files))

    # Update all archives.
    for archive_path, source_directory, files in builds:
        updated = update_archive(archive_path, source_directory, files)
        status = "Updated" if updated else "Unchanged"

        print(
            f"{status}: {archive_path} "
            f"({len(files)} files from {source_directory.name})"
        )


if __name__ == "__main__":
    main()