import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from api import railradar_client
from database import db_manager
from services import live_service, train_service
from utils import formatters, validators


class TestValidators(unittest.TestCase):
    def test_pnr_and_time_validation(self):
        pnr, err = validators.validate_pnr("4123-456-789")
        self.assertEqual(pnr, "4123456789")
        self.assertIsNone(err)

        bad_pnr, err = validators.validate_pnr("12345")
        self.assertIsNone(bad_pnr)
        self.assertIsNotNone(err)

        t_ok, err = validators.validate_optional_time("08:30")
        self.assertEqual(t_ok, "08:30")
        self.assertIsNone(err)

        _, err = validators.validate_optional_time("25:99")
        self.assertIsNotNone(err)


class TestOfflineDirectoryAndCaching(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.db_path = self.tmp.name
        db_manager.setup_database(self.db_path)

    def tearDown(self):
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def test_offline_directory_saves_api_calls(self):
        db_manager.save_trains_directory(
            {"12124": "Deccan Queen SF Express", "12951": "Mumbai Rajdhani"},
            db_path=self.db_path,
        )
        db_manager.save_stations_directory(
            {"PUNE": "Pune Jn", "CSMT": "Chhatrapati Shivaji Maharaj T"},
            db_path=self.db_path,
        )
        t_cnt, s_cnt = db_manager.get_directory_counts(db_path=self.db_path)
        self.assertEqual((t_cnt, s_cnt), (2, 2))

        hits = db_manager.search_local_trains("Deccan", db_path=self.db_path)
        self.assertEqual(hits[0], ("12124", "Deccan Queen SF Express"))

        st_hits = db_manager.search_local_stations("Pune", db_path=self.db_path)
        self.assertEqual(st_hits[0], ("PUNE", "Pune Jn"))

    def test_cache_hit_counter_and_cooldown(self):
        db_manager.save_cache("live_12951_active", {"success": True, "data": {}}, db_path=self.db_path)
        data, age = db_manager.get_cache("live_12951_active", max_age_minutes=3, db_path=self.db_path)
        self.assertIsNotNone(data)
        self.assertEqual(age, "just now")
        stats = db_manager.get_usage_stats(db_path=self.db_path)
        self.assertEqual(stats["cache_hits"], 1)

    def test_builtin_station_resolution_uses_zero_api_calls(self):
        # Even without syncing directory, built-in major cities resolve offline
        with patch.object(railradar_client, "search_stations_lookup") as mock_api:
            with patch.object(db_manager, "DB_PATH", self.db_path):
                code, err = train_service.resolve_station_input("Pune")
                self.assertEqual(code, "PUNE")
                self.assertIsNone(err)
                mock_api.assert_not_called()


class TestAllEndpointParsers(unittest.TestCase):
    def test_live_status_and_timeline(self):
        payload = {
            "success": True,
            "data": {
                "train": {"number": "12919", "name": "Malwa SF Express", "type": "Superfast"},
                "startDate": "2026-12-23",
                "lastUpdatedAt": "2026-12-23T19:15:00+05:30",
                "isLive": True,
                "status": "running",
                "trackingMode": "gps",
                "delayMinutes": 10,
                "currentLocation": {
                    "station": {"code": "UJN", "name": "Ujjain Jn"},
                    "speedKmh": 92,
                    "bearingDegrees": 45,
                    "platform": "2",
                },
                "route": [
                    {
                        "sequence": 1,
                        "station": {"code": "DADN", "name": "Dr. Ambedkar Nagar"},
                        "scheduledDeparture": "2026-12-23T11:50:00+05:30",
                        "actualDeparture": "2026-12-23T11:52:00+05:30",
                        "delayMinutes": 2,
                        "distance": 0,
                        "platform": "1",
                        "status": "departed",
                        "provenance": "observed",
                    },
                    {
                        "sequence": 2,
                        "station": {"code": "UJN", "name": "Ujjain Jn"},
                        "scheduledArrival": "2026-12-23T13:45:00+05:30",
                        "actualArrival": "2026-12-23T13:55:00+05:30",
                        "delayMinutes": 10,
                        "distance": 79,
                        "platform": "2",
                        "status": "at-station",
                        "provenance": "observed",
                    },
                ],
                "exceptions": [],
            },
        }
        summary, stops, rows = formatters.parse_live_status("12919", payload)
        self.assertEqual(summary["train_name"], "Malwa SF Express")
        self.assertEqual(summary["speed"], "92 km/h")
        self.assertEqual(summary["bearing"], "45 deg")
        self.assertEqual(len(stops), 2)
        self.assertEqual(stops[1]["state"], "current")
        self.assertEqual(len(rows), 2)

    def test_coach_layout_parser(self):
        payload = {
            "success": True,
            "data": {
                "train": {"number": "12952", "name": "Mumbai Tejas Rajdhani"},
                "platform": "3",
                "rakeType": "LHB",
                "coaches": [
                    {"position": 1, "code": "LOCO", "classCode": "LOCO"},
                    {"position": 2, "code": "EOG", "classCode": "SLR"},
                    {"position": 3, "code": "B1", "classCode": "3A", "totalSeats": 72},
                    {"position": 4, "code": "A1", "classCode": "2A", "totalSeats": 52},
                    {"position": 5, "code": "H1", "classCode": "1A", "totalSeats": 24},
                ],
            },
        }
        parsed = formatters.parse_coach_layout("12952", payload, station_code="BRC")
        self.assertEqual(parsed["total_coaches"], 5)
        self.assertEqual(parsed["platform"], "3")
        self.assertEqual(parsed["coaches"][2]["type"], "3A")

    def test_delay_report_parser(self):
        payload = {
            "success": True,
            "data": {
                "train": {"number": "12124", "name": "Deccan Queen"},
                "averageDelayMinutes": 6,
                "onTimePercentage": 88.5,
                "totalRuns": 30,
                "rating": "A",
                "stations": [
                    {"station": {"code": "PUNE", "name": "Pune Jn"}, "averageDelayMinutes": 0, "onTimePercentage": 98.0, "runs": 30},
                    {"station": {"code": "CSMT", "name": "C Shivaji Maharaj T"}, "averageDelayMinutes": 9, "onTimePercentage": 82.0, "runs": 30},
                ],
            },
        }
        parsed = formatters.parse_delay_report("12124", payload)
        self.assertEqual(parsed["avg_delay_text"], "+6 min")
        self.assertEqual(parsed["on_time_pct"], "88.5%")
        self.assertEqual(len(parsed["rows"]), 2)

    def test_exceptions_and_journey_plan_and_pnr(self):
        exc_payload = {
            "success": True,
            "data": {
                "exceptions": [
                    {
                        "train": {"number": "11008", "name": "Deccan Express"},
                        "type": "cancelled",
                        "sourceStationName": "Pune Jn",
                        "destinationStationName": "C Shivaji Maharaj T",
                        "startDate": "2026-12-24",
                    }
                ]
            },
        }
        exc_parsed = formatters.parse_exceptions(exc_payload)
        self.assertEqual(exc_parsed["counts"]["cancelled"], 1)
        self.assertEqual(exc_parsed["cards"][0]["type_label"], "CANCELLED")

        plan_payload = {
            "success": True,
            "data": {
                "segments": [
                    {
                        "direct": [
                            {
                                "train": {"number": "12124", "name": "Deccan Queen"},
                                "from": {"code": "PUNE", "name": "Pune Jn", "departure": "07:15"},
                                "to": {"code": "CSMT", "name": "C Shivaji Maharaj T", "arrival": "10:25"},
                                "durationMinutes": 190,
                            }
                        ],
                        "connecting": [],
                    }
                ]
            },
        }
        itins = formatters.parse_journey_plan(plan_payload)
        self.assertEqual(len(itins), 1)
        self.assertEqual(itins[0]["kind"], "DIRECT")
        self.assertEqual(itins[0]["total_duration"], "3h 10m")

        pnr_payload = {
            "success": True,
            "data": {
                "train": {"number": "12951", "name": "Mumbai Rajdhani"},
                "fromStation": {"code": "MMCT", "name": "Mumbai Central"},
                "toStation": {"code": "NDLS", "name": "New Delhi"},
                "dateOfJourney": "2026-12-25",
                "journeyClass": "3A",
                "quota": "GN",
                "chartPrepared": True,
                "passengers": [
                    {"number": 1, "bookingStatus": "CNF/B3/42", "currentStatus": "CNF/B3/42", "coach": "B3", "berth": "42"}
                ],
            },
        }
        pnr_parsed = formatters.parse_pnr_status("4123456789", pnr_payload)
        self.assertEqual(pnr_parsed["chart_status"], "Chart Prepared")
        self.assertEqual(pnr_parsed["passengers"][0]["tag"], "ontime")



class TestSmartInputFormats(unittest.TestCase):
    def test_flexible_date_and_time_normalization(self):
        self.assertEqual(validators.validate_optional_date("24/12/2026"), ("2026-12-24", None))
        self.assertEqual(validators.validate_optional_date("24-12-2026"), ("2026-12-24", None))
        self.assertEqual(validators.validate_optional_date("2026-12-24"), ("2026-12-24", None))

        self.assertEqual(validators.validate_optional_time("8:30"), ("08:30", None))
        self.assertEqual(validators.validate_optional_time("8:30 PM"), ("20:30", None))
        self.assertEqual(validators.validate_optional_time("12:15 AM"), ("00:15", None))
        self.assertEqual(validators.validate_optional_time("8.45"), ("08:45", None))

    def test_picked_train_format_extraction(self):
        val, err = validators.validate_train_number("12124 - Deccan Queen SF Express")
        self.assertEqual(val, "12124")
        self.assertIsNone(err)

    def test_city_station_chooser_shows_all_city_stations(self):
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        try:
            db_manager.setup_database(tmp.name)
            mumbai = db_manager.search_stations_with_city("Mumbai", db_path=tmp.name)
            codes = {c for c, _, _ in mumbai}
            self.assertTrue({"CSMT", "MMCT", "LTT", "BDTS", "DR"}.issubset(codes))

            pune = db_manager.search_stations_with_city("Pune", db_path=tmp.name)
            pune_codes = {c for c, _, _ in pune}
            self.assertIn("PUNE", pune_codes)
            self.assertIn("SVJR", pune_codes)

            goa = db_manager.search_stations_with_city("Goa", db_path=tmp.name)
            goa_codes = {c for c, _, _ in goa}
            self.assertIn("MAO", goa_codes)
        finally:
            if os.path.exists(tmp.name):
                os.remove(tmp.name)


if __name__ == "__main__":
    unittest.main()
