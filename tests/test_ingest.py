from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from src.ingest import load_source, validate


class TestHiraSnapshots(TestCase):
    def test_archived_file_adds_uncovered_year_and_legacy_amount_is_read(self):
        header = "진료년도,시도,행위코드,환자수,진료금액\n"
        with TemporaryDirectory() as directory:
            raw = Path(directory)
            (raw / "hira_by_region.csv").write_text(header + "2013,서울,MX122,2,100\n", encoding="utf-8")
            (raw / "건강보험 시도별 통계_20251231.csv").write_text(
                header + "2013,서울,MX122,9,999\n2025,서울,MX122,3,200\n", encoding="cp949",
            )
            with patch("src.ingest.RAW_DIR", raw), patch.dict("os.environ", {"PUBLIC_DATA_CSV_URL": ""}):
                observations, diagnostics = load_source()

        amounts = validate(observations).query("metric == 'claimed_amount'").set_index("period")["value"]
        self.assertEqual(amounts.to_dict(), {"2013": 100.0, "2025": 200.0})
        self.assertEqual([entry["included_periods"] for entry in diagnostics], [["2013"], ["2025"]])
