import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from api import railradar_client
from database import db_manager
from services import train_service
from utils import formatters, validators


class TestRailRadarV1Parsing(unittest.TestCase):
    def test_between_stations_nested_v1_schema(self):
        """Verifies actual RailRadar v1 /v1/trains/between/{from}/{to} nested JSON."""
        payload = {
            "success": True,
            "data": {
                "from": {"code": "UJN", "name": "Ujjain Jn"},
                "to": {"code": "INDB", "name": "Indore Jn"},
                "trains": [
                    {
                        "train": {
                            "number": "12919",
                            "name": "Malwa SF Express",
                            "type": "Superfast Express",
                            "category": "Express",
                            "runningDays": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
                            "runningDaysBitmap": 127,
                            "classes": ["2A", "3A", "SL"],
                        },
                        "from": {
                            "code": "UJN",
                            "name": "Ujjain Jn",
                            "city": "Ujjain",
                            "departure": "03:05",
                            "platform": "2",
                            "day": 1,
                        },
                        "to": {
                            "code": "INDB",
                            "name": "Indore Jn",
                            "city": "Indore",
                            "arrival": "04:55",
                            "platform": "1",
                            "day": 1,
                        },
                        "distanceKm": 79,
                        "live": {"delayMinutes": 14, "status": "running"},
                    }
                ],
            },
        }
        meta, cards = formatters.parse_trains_between(payload, "UJN", "INDB")
        self.assertEqual(meta["count"], 1)
        self.assertEqual(meta["from_label"], "Ujjain Jn (UJN)")
        card = cards[0]
        self.assertEqual(card["train_number"], "12919")
        self.assertEqual(card["train_name"], "Malwa SF Express")
        self.assertEqual(card["train_type"], "Superfast Express")
        self.assertEqual(card["dep_time"], "03:05")
        self.assertEqual(card["arr_time"], "04:55")
        self.assertEqual(card["duration_text"], "1h 50m")  # Auto-computed from 03:05 -> 04:55!
        self.assertEqual(card["distance_text"], "79 km")
        self.assertEqual(card["from_platform"], "2")
        self.assertEqual(card["runs_on"], "Daily")
        self.assertEqual(card["live_text"], "+14 min")
        self.assertEqual(card["live_tag"], "minor_delay")

    def test_live_status_v1_iso_timestamps_and_nested_stations(self):
        """Verifies actual RailRadar v1 /v1/trains/{number}/live with ISO times & nested station."""
        payload = {
            "success": True,
            "data": {
                "train": {"number": "12919", "name": "Malwa SF Express", "type": "Superfast Express"},
                "startDate": "2026-11-02",
                "lastUpdatedAt": "2026-11-02T19:15:00+05:30",
                "isLive": True,
                "status": "running",
                "trackingMode": "gps",
                "delayMinutes": 12,
                "currentLocation": {
                    "station": {"code": "UJN", "name": "Ujjain Jn"},
                    "speedKmh": 86.4,
                    "segmentProgress": 0.5,
                    "platform": "3",
                },
                "route": [
                    {
                        "sequence": 1,
                        "station": {"code": "DADN", "name": "Dr. Ambedkar Nagar"},
                        "scheduledArrival": None,
                        "scheduledDeparture": "2026-11-02T11:50:00+05:30",
                        "actualDeparture": "2026-11-02T11:52:00+05:30",
                        "delayMinutes": 2,
                        "distance": 0,
                        "platform": "1",
                        "status": "departed",
                        "provenance": "observed",
                    },
                    {
                        "sequence": 2,
                        "station": {"code": "UJN", "name": "Ujjain Jn"},
                        "scheduledArrival": "2026-11-02T13:45:00+05:30",
                        "actualArrival": "2026-11-02T13:57:00+05:30",
                        "scheduledDeparture": "2026-11-02T13:55:00+05:30",
                        "delayMinutes": 12,
                        "distance": 79.5,
                        "platform": "3",
                        "status": "at-station",
                        "provenance": "observed",
                    },
                    {
                        "sequence": 3,
                        "station": {"code": "BPL", "name": "Bhopal Jn"},
                        "scheduledArrival": "2026-11-02T17:15:00+05:30",
                        "expectedArrival": "2026-11-02T17:27:00+05:30",
                        "scheduledDeparture": "2026-11-02T17:25:00+05:30",
                        "delayMinutes": 12,
                        "distance": 262,
                        "platform": "2",
                        "status": "upcoming",
                        "provenance": "predicted",
                    },
                ],
                "exceptions": [],
            },
        }
        summary, rows = formatters.parse_live_status("12919", payload)
        self.assertEqual(summary["train_name"], "Malwa SF Express")
        self.assertEqual(summary["location"], "Ujjain Jn (UJN)")
        self.assertEqual(summary["delay_text"], "+12 min")
        self.assertEqual(summary["platform"], "3")
        self.assertEqual(summary["speed"], "86 km/h")
        self.assertIn("Bhopal Jn (BPL)", summary["next_halt"])
        self.assertIn("17:27", summary["next_halt"])
        self.assertEqual(rows[0]["values"][5], "11:50")  # Clean HH:MM from ISO!
        self.assertEqual(rows[1]["tag"], "current")

    def test_schedule_nested_station_and_halt_minutes(self):
        payload = {
            "success": True,
            "data": {
                "train": {
                    "number": "12124",
                    "name": "Deccan Queen SF Express",
                    "type": "Superfast Express",
                    "runningDaysBitmap": 127,
                },
                "route": [
                    {
                        "sequence": 1,
                        "station": {"code": "PUNE", "name": "Pune Jn"},
                        "scheduledDeparture": "07:15",
                        "arrivalDay": 1,
                        "distance": 0,
                        "platform": "1",
                    },
                    {
                        "sequence": 2,
                        "station": {"code": "LNL", "name": "Lonavala"},
                        "scheduledArrival": "08:13",
                        "scheduledDeparture": "08:15",
                        "haltMinutes": 2,
                        "arrivalDay": 1,
                        "distance": 64,
                        "platform": "2",
                    },
                    {
                        "sequence": 3,
                        "station": {"code": "CSMT", "name": "C Shivaji Maharaj T"},
                        "scheduledArrival": "10:25",
                        "arrivalDay": 1,
                        "distance": 192,
                        "platform": "11",
                    },
                ],
            },
        }
        summary, rows, export_rows = formatters.parse_train_schedule("12124", payload)
        self.assertEqual(summary["train_name"], "Deccan Queen SF Express")
        self.assertEqual(summary["duration"], "3h 10m")
        self.assertEqual(summary["distance"], "192 km")
        self.assertEqual(summary["runs_on"], "Daily")
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1]["values"][5], "2m")

    def test_station_board_and_cancellation(self):
        payload = {
            "success": True,
            "data": {
                "station": {"code": "PUNE", "name": "Pune Jn"},
                "window": {"from": "06:00", "to": "10:00"},
                "trains": [
                    {
                        "train": {"number": "12124", "name": "Deccan Queen", "type": "Superfast"},
                        "stop": {"scheduledArrival": None, "scheduledDeparture": "07:15", "platform": "1"},
                        "live": {"status": "at-station", "delayMinutes": 0, "expectedDepartureTime": "07:15"},
                    },
                    {
                        "train": {"number": "11008", "name": "Deccan Express", "type": "Express"},
                        "stop": {"scheduledArrival": None, "scheduledDeparture": "15:15"},
                        "live": {"type": "cancelled", "expectedDepartureTime": "15:15"},
                    },
                ],
            },
        }
        summary, rows = formatters.parse_station_board("PUNE", payload)
        self.assertEqual(summary["station_name"], "Pune Jn")
        self.assertEqual(rows[0]["tag"], "current")
        self.assertEqual(rows[1]["tag"], "delayed")
        self.assertEqual(rows[1]["values"][8], "Cancelled")


class TestDatabaseAndServices(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.db_path = self.tmp.name
        db_manager.setup_database(self.db_path)

    def tearDown(self):
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def test_cached_train_name_fallback(self):
        db_manager.save_cache(
            "schedule_12951_halts_1",
            {"success": True, "data": {"train": {"number": "12951", "name": "Mumbai Rajdhani"}}},
            db_path=self.db_path,
        )
        name = db_manager.get_cached_train_name("12951", db_path=self.db_path)
        self.assertEqual(name, "Mumbai Rajdhani")

    def test_resolve_station_paren_format(self):
        code, err = train_service.resolve_station_input("Pune Jn (PUNE)")
        self.assertEqual(code, "PUNE")
        self.assertIsNone(err)

    def test_api_quota_headers(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.headers = {
            "X-RateLimit-Remaining-Month": "472",
            "X-RateLimit-Limit-Month": "500",
        }
        mock_resp.json.return_value = {"success": True, "data": {}}
        with patch.object(railradar_client, "API_KEY", "rg_demo_key"):
            with patch.object(railradar_client.requests, "get", return_value=mock_resp):
                railradar_client.make_request("/v1/trains/12951")
                q = railradar_client.get_last_quota()
                self.assertEqual(q["month_remaining"], "472")


if __name__ == "__main__":
    unittest.main()
