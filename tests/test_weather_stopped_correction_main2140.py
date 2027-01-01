"""Mistyped weather stopped_at is correctable on its screen.

Hand numbers (today 2027-01-11, site opened 2026-12-01):
WS-2140S6 wind 52 vs 45, stopped typed 2027-01-06 10:30 (really
10:00), resumed 11:30, 14 workers -> 60 minutes, 840
worker-minutes. Correcting stopped_at to 10:00 -> 90 minutes,
1260 worker-minutes. WS-2140S6B same condition/work 08:00-12:00,
2 workers -> 240 minutes; totals live 2, minutes 330,
worker-minutes 1740. Blank, future, after-resumed, identical and
into-identical-live corrections are refused, nothing stored.
"""

from tests.test_weather_stops3097 import WeatherStops3097Tests


class WeatherStoppedCorrection2140Tests(WeatherStops3097Tests):
    def test_stopped_at_correction(self) -> None:
        self.create(
            stop_id="WS-2140S6",
            stopped_at="2027-01-06 10:30",
            resumed_at="2027-01-06 11:30",
        )
        self.create(
            stop_id="WS-2140S6B",
            stopped_at="2027-01-06 08:00",
            resumed_at="2027-01-06 12:00",
            workers_affected="2",
        )
        body = self.get_ok("/weather-stops")
        self.assertIn("stopped minutes: 300", body)
        self.assertIn("worker-minutes: 1320", body)
        pk = self.sql("SELECT id FROM weather_stops WHERE stop_id='WS-2140S6'")[0][0]
        detail = self.get_ok(f"/weather-stops/{pk}")
        self.assertIn("name='stopped_at'", detail)
        self.assertIn("2027-01-06 10:30", detail)

        def correct(stopped: str | None, pk_: object = pk) -> tuple[str, str]:
            fields = {
                "form": "correct",
                "measured_value": "52",
                "threshold_value": "45",
                "resumed_at": "2027-01-06 11:30",
                "reason": "Crane log2140S6",
                "actor": "Mona2140S6",
                "event_date": "2027-01-07",
            }
            if stopped is not None:
                fields["stopped_at"] = stopped
            status, _h, text = self.c.post(f"/weather-stops/{pk_}", fields)
            return status, text

        # Blank, future and after-resumed are refused by name.
        for bad in ("", "2027-01-12 10:00", "2027-01-06 11:45"):
            status, text = correct(bad)
            self.assertFalse(status.startswith("303"), (bad, status))
            self.assertIn("stopped_at", text)
        self.assertEqual(
            self.sql("SELECT stopped_at FROM weather_stops WHERE id=?", (pk,)),
            [("2027-01-06 10:30",)],
        )
        # The real correction stands; duration moves with it.
        status, _text = correct("2027-01-06 10:00")
        self.assertTrue(status.startswith("303"), status)
        body = self.get_ok("/weather-stops")
        self.assertIn("stopped minutes: 330", body)
        self.assertIn("worker-minutes: 1740", body)
        detail = self.get_ok(f"/weather-stops/{pk}")
        self.assertIn("stopped 2027-01-06 10:30 -&gt; 2027-01-06 10:00", detail)
        # Identical correction refused; absent field keeps recorded.
        status, text = correct("2027-01-06 10:00")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("nothing would change", text)
        status, _text = correct(None)
        self.assertFalse(status.startswith("303"), status)
        # Correcting B into A's identical live stop is refused.
        pkb = self.sql("SELECT id FROM weather_stops WHERE stop_id='WS-2140S6B'")[0][0]
        fields = {
            "form": "correct",
            "measured_value": "52",
            "threshold_value": "45",
            "stopped_at": "2027-01-06 10:00",
            "resumed_at": "2027-01-06 12:00",
            "reason": "Crane log2140S6",
            "actor": "Mona2140S6",
            "event_date": "2027-01-07",
        }
        status, _h, text = self.c.post(f"/weather-stops/{pkb}", fields)
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("WS-2140S6", text)
        self.assertEqual(
            self.sql("SELECT stopped_at FROM weather_stops WHERE id=?", (pkb,)),
            [("2027-01-06 08:00",)],
        )
        # CSV carries the corrected moment and duration.
        status, _h, text = self.c.request("GET", "/weather-stops.csv")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2027-01-06 10:00", text)
        self.assertIn(",90,14,1260,", text)
