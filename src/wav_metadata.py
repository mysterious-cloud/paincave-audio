"""WAV metadata handling — preserve INFO chunk fields through processing."""

import soundfile as sf
from pathlib import Path

# Standard INFO chunk fields supported by libsndfile
INFO_FIELDS = ('title', 'artist', 'album', 'date', 'comment', 'copyright',
               'software', 'license', 'tracknumber', 'genre')


def read_metadata(path: str | Path) -> dict:
    """Read all metadata from a WAV file."""
    with sf.SoundFile(str(path)) as f:
        meta = {}
        for field in INFO_FIELDS:
            try:
                value = getattr(f, field, None)
                if value:
                    meta[field] = value
            except RuntimeError:
                pass  # Field not supported for this format
        return meta


def write_metadata(path: str | Path, metadata: dict) -> None:
    """Write metadata to an existing WAV file."""
    if not metadata:
        return
    with sf.SoundFile(str(path), 'r+') as f:
        for field in INFO_FIELDS:
            if field in metadata:
                try:
                    setattr(f, field, metadata[field])
                except RuntimeError:
                    pass  # Field not supported


def copy_metadata(src_path: str | Path, dst_path: str | Path) -> dict:
    """Copy metadata from source to destination WAV file."""
    meta = read_metadata(src_path)
    write_metadata(dst_path, meta)
    return meta
