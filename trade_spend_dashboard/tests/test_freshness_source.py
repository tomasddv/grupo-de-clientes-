import io
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from freshness_source import answer_freshness, freshness_question, parse_freshness


class FreshnessSourceTest(unittest.TestCase):
    def test_reads_lot_blocks_and_answers_followup(self):
        raw = pd.DataFrame([
            ["Cod", "Descripcion", "Stock_lote", "Fecha_vencimiento", "Stock_lote", "Fecha_vencimiento"],
            [1234, "QUILMES LATA 269", 10, pd.Timestamp("2027-01-15"), 0, pd.Timestamp("2027-02-01")],
            [4567, "BRAHMA LATA 269", 5, pd.Timestamp("2027-03-03"), None, None],
        ])
        output = io.BytesIO()
        raw.to_excel(output, index=False, header=False)
        lots = parse_freshness("plantillafrescura Trelew.xlsx", output.getvalue())
        self.assertEqual(len(lots), 2)
        self.assertTrue(freshness_question("Cuando vence el 1234?"))
        answer, detail, code = answer_freshness("Cuando vence el 1234?", lots)
        self.assertEqual(code, "1234")
        self.assertEqual(detail["Vencimiento"].tolist(), ["15/01/2027"])
        _, detail, code = answer_freshness("Y cuando vence?", lots, code)
        self.assertEqual(code, "1234")
        self.assertEqual(len(detail), 1)


if __name__ == "__main__":
    unittest.main()
