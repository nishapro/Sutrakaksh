"""Export the CBSE 2026-27 Master Curriculum workbook to docs/CBSE_2026_27_Master_Curriculum.xlsx."""
from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from services.curriculum_workbook import build_master_curriculum_workbook


class Command(BaseCommand):
    help = "Export the CBSE 2026-27 Master Curriculum Excel workbook."

    def add_arguments(self, parser):
        parser.add_argument(
            "--output",
            default=str(Path(settings.BASE_DIR) / "docs" / "CBSE_2026_27_Master_Curriculum.xlsx"),
            help="Output .xlsx path",
        )

    def handle(self, *args, **options):
        out_path = Path(options["output"])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        wb = build_master_curriculum_workbook()
        wb.save(out_path)
        self.stdout.write(self.style.SUCCESS(f"Exported CBSE 2026-27 Master Curriculum workbook to {out_path}"))
