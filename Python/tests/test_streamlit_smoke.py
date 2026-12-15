import sys
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


class TestStreamlitAppSmoke(unittest.TestCase):
    def test_streamlit_app_renders_sample_dataset_without_error(self) -> None:
        app_path = PROJECT_ROOT / "streamlit_app.py"
        at = AppTest.from_file(str(app_path), default_timeout=30)
        at.run()

        self.assertFalse(at.exception, f"Streamlit raised exception: {at.exception}")
        self.assertGreaterEqual(len(at.metric), 5)
        self.assertEqual(at.metric[0].label, "Total Loans")
        self.assertEqual(at.metric[0].value, "5,000")


if __name__ == "__main__":
    unittest.main()
