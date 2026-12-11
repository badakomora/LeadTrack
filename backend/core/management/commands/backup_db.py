import sqlite3
from datetime import datetime
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Consistent online backup of the SQLite database. Usage: backup_db [--dir backups] [--keep 30]"

    def add_arguments(self, parser):
        parser.add_argument("--dir", default="backups")
        parser.add_argument("--keep", type=int, default=30)

    def handle(self, *a, dir, keep, **o):
        out = Path(dir); out.mkdir(parents=True, exist_ok=True)
        dest = out / f"leadtrack-{datetime.now():%Y%m%d-%H%M%S}.sqlite3"
        src = sqlite3.connect(str(settings.DATABASES["default"]["NAME"]))
        dst = sqlite3.connect(dest)
        with dst:
            src.backup(dst)
        src.close(); dst.close()
        for old in sorted(out.glob("leadtrack-*.sqlite3"))[:-keep]:
            old.unlink()
        self.stdout.write(f"Backup written to {dest}")
