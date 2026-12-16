from pathlib import Path
import tempfile
import unittest
import pandas as pd
from Analysis import load_data, summarize, write_report, METRICS


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        pd.DataFrame({"City": ["Alpha", "Beta"], "Country": ["X", "X"]}).to_csv(self.folder / "city_attributes.csv", index=False)
        times = ["2012-10-01 12:00:00", "2012-10-01 13:00:00"]
        values = {
            "temperature": ([273.15, 283.15], [None, 303.15]),
            "humidity": ([50, 60], [None, 101]),
            "pressure": ([1012, 1010], [None, 1011]),
            "wind_speed": ([3, 4], [None, -2]),
            "wind_direction": ([90, 180], [None, 370]),
            "weather_description": ([" Clear ", "haze"], [None, "rain"]),
        }
        for metric, file in METRICS.items():
            a,b = values[metric]
            pd.DataFrame({"datetime": times, "Alpha": a, "Beta": b}).to_csv(self.folder/file,index=False)

    def tearDown(self):
        self.temp.cleanup()

    def test_kelvin_conversion_and_missing_no_leak(self):
        data=load_data(self.folder)
        self.assertAlmostEqual(data.loc[(pd.Timestamp("2012-10-01 12:00"), "Alpha"), "temperature"],0)
        self.assertTrue(pd.isna(data.loc[(pd.Timestamp("2012-10-01 12:00"), "Beta"),"temperature"]))
        self.assertAlmostEqual(data.loc[(pd.Timestamp("2012-10-01 13:00"),"Beta"),"temperature"],30)

    def test_invalid_values_and_description_cleaning(self):
        data=load_data(self.folder)
        row=data.loc[(pd.Timestamp("2012-10-01 13:00"),"Beta")]
        self.assertTrue(row[["humidity","wind_speed","wind_direction"]].isna().all())
        self.assertEqual(data.iloc[0]["weather_description"],"clear")

    def test_coverage_ranking(self):
        ranks,quality=summarize(load_data(self.folder))
        self.assertAlmostEqual(quality.loc["temperature","coverage"],.75)
        self.assertTrue(ranks.loc["Alpha","eligible"])
        self.assertFalse(ranks.loc["Beta","eligible"])

    def test_filters_and_sample(self):
        df=load_data(self.folder,["Alpha"],end="2012-10-01 13:00:00")
        self.assertEqual(len(df),1)
        self.assertEqual(len(load_data(self.folder,sample_rows=1)),2)
        with self.assertRaises(ValueError):
            load_data(self.folder,["Unknown"])

    def test_duplicate_timestamps_rejected(self):
        f=self.folder/"humidity.csv"
        raw=pd.read_csv(f)
        pd.concat([raw,raw.iloc[:1]]).to_csv(f,index=False)
        with self.assertRaisesRegex(ValueError,"duplicate"):
            load_data(self.folder)

    def test_outer_join_retains_nonmatching_timestamp(self):
        f=self.folder/"pressure.csv"
        raw=pd.read_csv(f)
        raw.loc[1,"datetime"]="2012-10-01 14:00:00"
        raw.to_csv(f,index=False)
        data=load_data(self.folder)
        self.assertEqual(len(data),6)
        self.assertTrue(pd.isna(data.loc[(pd.Timestamp("2012-10-01 14:00"),"Alpha"),"temperature"]))

    def test_report_outputs(self):
        report=write_report(load_data(self.folder),self.folder/"output",sample_rows=2)
        self.assertIn("Preview only",report.read_text())
        self.assertIn("data:image/png;base64",report.read_text())
        self.assertTrue((report.parent/"city_summary.csv").is_file())
        self.assertTrue((report.parent/"data_quality.csv").is_file())

if __name__ == "__main__":
    unittest.main()
