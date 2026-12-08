import io
import sys
import unittest
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nabs_prices import answer_nabs_prices, parse_price_book, price_question


class NabsPricesTest(unittest.TestCase):
    def setUp(self):
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.title = "Hoja1"
        sheet["C8"] = "GASEOSAS VALUE"
        sheet["E8"] = "MIRINDA 2,25LTS"
        sheet["Q8"] = "GASEOSAS VALUE"
        sheet["S8"] = "MIRINDA 2,25LTS"
        for row, quantity, cost, suggested in [(10, 1, 2324, 3021.2), (13, 2, 2227, 2895.1)]:
            sheet.cell(row, 3, f"{quantity} bulto")
            sheet.cell(row, 4, "PRECIO COSTO")
            sheet.cell(row, 5, cost)
            sheet.cell(row + 1, 4, "SUGERIDO")
            sheet.cell(row + 1, 5, suggested)
        sheet["Q10"] = "1 bulto"
        sheet["R10"] = "PRECIO COSTO"
        sheet["S10"] = 2324
        sheet["R11"] = "SUGERIDO"
        sheet["S11"] = 3021.2
        output = io.BytesIO()
        workbook.save(output)
        self.prices = parse_price_book(output.getvalue())

    def test_price_by_quantity_and_caliber(self):
        self.assertTrue(price_question("Cuánto cuesta la escalonada de Mirinda 2,25?"))
        _, detail = answer_nabs_prices("precio de 2 bultos de Mirinda 2,25", self.prices)
        self.assertEqual(len(detail), 1)
        self.assertEqual(detail.iloc[0]["Costo"], "$ 2.227,00")
        self.assertEqual(detail.iloc[0]["Sugerido"], "$ 2.895,10")

    def test_drop_and_unknown_product(self):
        _, detail = answer_nabs_prices("escalonada mirinda alto drop", self.prices)
        self.assertEqual(detail["Drop"].tolist(), ["Alto drop"])
        answer, detail = answer_nabs_prices("escalonada red bull", self.prices)
        self.assertIn("No encontré", answer)
        self.assertIsNone(detail)


if __name__ == "__main__":
    unittest.main()
