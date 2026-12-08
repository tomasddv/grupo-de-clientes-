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

    def test_fecha_by_code_and_partial_product(self):
        lots = pd.DataFrame([
            {"Ciudad": "Trelew", "Código": "29743", "Producto": "QUILMES 1890 CAN X24 473CC SMK", "Stock lote": 8, "Vencimiento": pd.Timestamp("2027-06-07")},
            {"Ciudad": "Madryn", "Código": "51290", "Producto": "QUILMES 1890 CAN 4X4 710CC", "Stock lote": 5, "Vencimiento": pd.Timestamp("2027-07-01")},
        ])
        self.assertTrue(freshness_question("fecha de 29743"))
        _, detail, code = answer_freshness("fecha de 29743", lots, "51290")
        self.assertEqual(code, "29743")
        self.assertEqual(detail.iloc[0]["Vencimiento"], "07/06/2027")
        _, detail, code = answer_freshness("fecha de 1890 laton", lots)
        self.assertEqual(code, "51290")
        self.assertEqual(detail.iloc[0]["Vencimiento"], "01/07/2027")
        answer, detail, code = answer_freshness("fecha de 99999", lots, "51290")
        self.assertIn("No encontré", answer)
        self.assertIsNone(detail)


if __name__ == "__main__":
    unittest.main()
