import unittest
from src.fetch_hira import extract_records

class FetchHiraTests(unittest.TestCase):
    def test_extract_records_reads_rows_and_total(self):
        rows, total = extract_records({"data": [{"행위코드": "MX122"}], "totalCount": 1})
        self.assertEqual(rows[0]["행위코드"], "MX122")
        self.assertEqual(total, 1)

    def test_extract_records_accepts_missing_total(self):
        rows, total = extract_records({"data": [{"행위코드": "KR006"}]})
        self.assertEqual(len(rows), 1)
        self.assertIsNone(total)

    def test_extract_records_rejects_api_error_shape(self):
        with self.assertRaises(ValueError):
            extract_records({"code": "ERROR", "message": "invalid key"})

if __name__ == "__main__":
    unittest.main()
