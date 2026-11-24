"""Install the reviewed Schott Raindrop PDF and its Linux Practice page map."""

import argparse
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import sqlite3

from chopin.platform.files import LOCAL_FILES, staging_path
from chopin.platform.linux.paths import data_root

SOURCE = 'https://imslp.eu/files/imglnks/euimg/0/0b/IMSLP930923-PMLP2344-CHOPIN-Pelude_No._15.pdf'
EDITION = 'Schott · Emil von Sauer · ED 09200 (1952)'
PDF_NAME = 'schott_raindrop_930923.pdf'
PDF_HASH = 'cbe9b0a880f54da8a80ddc4db285e67be5dc043ba6a619ac0814506819de03ce'
REFERENCE_HASH = '234bbd2ffd25fbc8501d13eec440439eae825a7c2ed9686ac0f91c7d20351779'
NOTES_HASH = '5c5065460927833c2a029a513e078e1c97adf574827c0447a7111330af0e0a9f'
PAGE_MAP = ((1, 4), (24, 5), (48, 6), (68, 7))


def install(root: Path, source: Path) -> bool:
    """Return whether the reviewed score was installed, preserving custom data."""
    pdf = source.read_bytes()
    if sha256(pdf).hexdigest() != PDF_HASH:
        raise ValueError('The PDF does not match the reviewed IMSLP #930923 file')

    database = (root.resolve() / 'studio.sqlite3').as_uri()
    with closing(sqlite3.connect(database + '?mode=rw', uri=True, timeout=15)) as db, db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN IMMEDIATE')
        piece = db.execute(
            "SELECT volume_id, start_page, end_page, printed_page FROM pieces WHERE id='p28-15'"
        ).fetchone()
        volume = db.execute(
            "SELECT filename, pages FROM volumes WHERE id='schott'"
        ).fetchone()
        links = tuple(db.execute(
            "SELECT measure, pdf_page FROM page_maps WHERE piece_id='p28-15' ORDER BY measure"
        ))
        references = db.execute(
            "SELECT filename, notes FROM symbolic_scores WHERE piece_id='p28-15'"
        ).fetchall()
        if len(references) != 1:
            raise ValueError('The page map requires the single reviewed first-edition reference')
        filename, notes = references[0]
        reference = root / 'references' / filename
        if (sha256(notes.encode()).hexdigest() != NOTES_HASH
                or not reference.is_file()
                or sha256(reference.read_bytes()).hexdigest() != REFERENCE_HASH):
            raise ValueError('The installed reference or stored numbering differs from the reviewed snapshot')

        target = root / 'scores' / PDF_NAME
        if target.exists() and target.read_bytes() != pdf:
            raise ValueError(f'Preserving a different file at {target}')
        if (piece, volume, links) == (('schott', 4, 7, '4'), (PDF_NAME, 7), PAGE_MAP) and target.is_file():
            return False
        if (piece not in (('schott', None, None, ''), ('schott', None, None, None))
                or volume != (None, None) or links):
            raise ValueError('Preserving the existing score assignment, page range or page calibration')

        # Publish the exact bytes before committing the library rows. If the
        # database transaction fails, a retry can reuse the unassigned file.
        if not target.is_file():
            with staging_path(LOCAL_FILES, target) as staged:
                with staged.open('wb') as output:
                    output.write(pdf)
                    LOCAL_FILES.sync(output)
                target.hardlink_to(staged)
        LOCAL_FILES.sync_directory(target.parent)
        db.execute(
            "UPDATE volumes SET source=?, edition=?, filename=?, pages=7 WHERE id='schott'",
            (SOURCE, EDITION, PDF_NAME),
        )
        db.execute(
            "UPDATE pieces SET start_page=4, end_page=7, printed_page='4' WHERE id='p28-15'"
        )
        db.executemany(
            "INSERT INTO page_maps(piece_id, measure, pdf_page) VALUES('p28-15', ?, ?)",
            PAGE_MAP,
        )
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf', type=Path, help='Local copy of IMSLP #930923')
    parser.add_argument('--data-dir', type=Path, default=data_root())
    args = parser.parse_args()
    try:
        changed = install(args.data_dir, args.pdf)
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.exit(1, f'Raindrop installation failed: {exc}\n')
    print('Installed Schott Raindrop with four page links.' if changed else 'Schott Raindrop already installed.')


if __name__ == '__main__':
    main()
