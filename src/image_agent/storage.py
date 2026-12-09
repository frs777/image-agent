from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path


class OutputWriter:
    """Atomically create a new file without replacing an existing path."""

    def write_new(self, path: str | os.PathLike[str], data: bytes) -> Path:
        if not isinstance(data, bytes):
            raise TypeError("Output payload must be bytes")

        target = Path(path)
        if not target.name:
            raise ValueError("Output path must name a file")
        target.parent.mkdir(parents=True, exist_ok=True)

        temporary_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix=f".{target.name}.",
                suffix=".tmp",
                dir=target.parent,
                delete=False,
            ) as temporary:
                temporary_path = temporary.name
                temporary.write(data)
                temporary.flush()
                os.fsync(temporary.fileno())

            # A hard link is atomic and fails if target already exists; unlike
            # os.replace(), it cannot silently overwrite a user file.
            os.link(temporary_path, target)
            return target
        finally:
            if temporary_path is not None:
                try:
                    os.unlink(temporary_path)
                except FileNotFoundError:
                    pass

    def copy_to_new(
        self,
        source: str | os.PathLike[str],
        destination: str | os.PathLike[str],
    ) -> Path:
        """Atomically copy a file to an exact destination without replacing it."""
        source_path = Path(source)
        if not source_path.is_file():
            raise FileNotFoundError(f"Output file does not exist: {source_path}")

        target = Path(destination)
        if not target.name:
            raise ValueError("Output path must name a file")
        target.parent.mkdir(parents=True, exist_ok=True)

        temporary_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix=f".{target.name}.",
                suffix=".tmp",
                dir=target.parent,
                delete=False,
            ) as temporary:
                temporary_path = temporary.name
            shutil.copyfile(source_path, temporary_path)
            with open(temporary_path, "rb") as temporary:
                os.fsync(temporary.fileno())

            # A hard link is atomic and refuses an existing file or symlink.
            os.link(temporary_path, target)
            return target
        finally:
            if temporary_path is not None:
                try:
                    os.unlink(temporary_path)
                except FileNotFoundError:
                    pass

    def copy_to_replace(
        self,
        source: str | os.PathLike[str],
        destination: str | os.PathLike[str],
    ) -> Path:
        """Atomically copy a file over a destination after explicit authorization."""
        source_path = Path(source)
        if not source_path.is_file():
            raise FileNotFoundError(f"Output file does not exist: {source_path}")

        target = Path(destination)
        if not target.name:
            raise ValueError("Output path must name a file")
        if not target.parent.is_dir():
            raise FileNotFoundError(f"Output directory does not exist: {target.parent}")

        temporary_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix=f".{target.name}.",
                suffix=".tmp",
                dir=target.parent,
                delete=False,
            ) as temporary:
                temporary_path = temporary.name
            shutil.copyfile(source_path, temporary_path)
            with open(temporary_path, "rb") as temporary:
                os.fsync(temporary.fileno())

            os.replace(temporary_path, target)
            temporary_path = None
            return target
        finally:
            if temporary_path is not None:
                try:
                    os.unlink(temporary_path)
                except FileNotFoundError:
                    pass

    def copy_new(
        self,
        source: str | os.PathLike[str],
        directory: str | os.PathLike[str],
    ) -> Path:
        """Copy a completed file into a directory without replacing existing files."""
        source_path = Path(source)
        if not source_path.is_file():
            raise FileNotFoundError(f"Output file does not exist: {source_path}")

        target_dir = Path(directory)
        target_dir.mkdir(parents=True, exist_ok=True)
        stem, suffix = source_path.stem, source_path.suffix
        index = 1

        while True:
            name = source_path.name if index == 1 else f"{stem}-{index}{suffix}"
            target = target_dir / name
            temporary_path: str | None = None
            try:
                with tempfile.NamedTemporaryFile(
                    mode="wb",
                    prefix=f".{name}.",
                    suffix=".tmp",
                    dir=target_dir,
                    delete=False,
                ) as temporary:
                    temporary_path = temporary.name
                shutil.copyfile(source_path, temporary_path)
                try:
                    os.link(temporary_path, target)
                    return target
                except FileExistsError:
                    index += 1
            finally:
                if temporary_path is not None:
                    try:
                        os.unlink(temporary_path)
                    except FileNotFoundError:
                        pass
