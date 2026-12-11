import unittest

from tam_engine import TamInputs, calculate_range, calculate_tam


class TamEngineTests(unittest.TestCase):
    def test_calculation_is_reproducible(self):
        inputs = TamInputs(
            population=100,
            segment_share=0.5,
            annual_spend_per_customer=10,
            category_share=0.2,
            addressable_share=0.3,
            population_growth=0,
            years_from_source=0,
        )
        result = calculate_tam(inputs)
        self.assertEqual(result["eligible_customers"], 50)
        self.assertEqual(result["tam"], 30)

    def test_population_growth_applies_for_base_year(self):
        inputs = TamInputs(
            population=100,
            segment_share=1,
            annual_spend_per_customer=1,
            category_share=1,
            addressable_share=1,
            population_growth=0.1,
            years_from_source=2,
        )
        result = calculate_tam(inputs)
        self.assertAlmostEqual(result["tam"], 121)

    def test_uncertainty_range(self):
        result = calculate_range(100, 0.25)
        self.assertEqual(result, {"low": 75, "high": 125})


if __name__ == "__main__":
    unittest.main()
