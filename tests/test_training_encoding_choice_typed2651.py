"""Training/permits import encoding choice is read as typed.

Hand calc: one clean training row for W01. A typed encoding the
form never offered (banana, a script tag) or carrying a control
character (VT/FF/NEL around utf-8) is refused naming the field
and the typed value or its U+ code, 0 imported, count stays 0.
Empty stays the required-choice refusal. Clean utf-8 imports 1;
the permits door refuses FF+windows-1256 naming U+000C with
0 permits; a windows-1256 training file with an Arabic topic
imports and preserves the topic exactly, count 2.
"""

from datetime import date

from tests.test_training_permits import TrainingPermitsBase

HEADER = (
    "record_id,worker_id,topic,standard,training_date,"
    "trainer_or_evaluator,expiry_kind,expiry_or_review_date,"
    "trigger_event,trigger_date,evidence\n"
)
ROW = (
    "TR2651,W01,Crane,1926.1427,2030-01-10,T2651,osha_calendar,2035-01-10,,,cert2651\n"
)
PERMIT_HEADER = (
    "permit_id,type,site,location,company_id,issued_by,starts_at,"
    "ends_at,state,workers,controls,closed_at,close_note\n"
)


class TrainingEncodingChoiceTypedTests(TrainingPermitsBase):
    def setUp(self):
        super().setUp()
        # The training day itself: one after today is refused.
        self.c.app.today_fn = lambda: date(2030, 1, 10)

    def count(self, table):
        return self.sql(f"SELECT COUNT(*) FROM {table}")[0][0]

    def post_training(self, encoding, data):
        return self.c.post(
            "/training/import",
            {"encoding": encoding},
            files={"file": ("t.csv", data)},
        )

    def test_typed_encoding_refused_named_zero_imported(self):
        data = (HEADER + ROW).encode()
        cases = (
            ("banana", "banana"),
            ("\x0butf-8", "U+000B"),
            ("utf-8\x85", "U+0085"),
            ("<script>2651", "&lt;script&gt;2651"),
        )
        for encoding, named in cases:
            with self.subTest(encoding=repr(encoding)):
                _s, _h, body = self.post_training(encoding, data)
                self.assertIn("0 imported", body)
                self.assertIn("Encoding", body)
                self.assertIn(named, body)
                self.assertEqual(self.count("training_records"), 0)

    def test_empty_required_and_clean_choices_import(self):
        data = (HEADER + ROW).encode()
        _s, _h, body = self.post_training("", data)
        self.assertIn("0 imported", body)
        self.assertIn("never guessed", body)
        self.assertEqual(self.count("training_records"), 0)

        _s, _h, body = self.post_training("utf-8", data)
        self.assertIn("1 imported", body)
        self.assertEqual(self.count("training_records"), 1)

        # Permits door shares the same typed reading.
        _s, _h, body = self.c.post(
            "/permits/import",
            {"encoding": "\x0cwindows-1256"},
            files={"file": ("p.csv", PERMIT_HEADER.encode())},
        )
        self.assertIn("0 imported", body)
        self.assertIn("U+000C", body)
        self.assertEqual(self.count("permits"), 0)

        arabic = (
            HEADER + "TR2651B,W01,رافعة,1926.1427,2030-01-10,T2651,"
            "osha_calendar,2035-01-10,,,cert2651\n"
        ).encode("cp1256")
        _s, _h, body = self.post_training("windows-1256", arabic)
        self.assertIn("1 imported", body)
        self.assertEqual(self.count("training_records"), 2)
        topic = self.sql(
            "SELECT topic FROM training_records WHERE record_id='TR2651B'"
        )[0][0]
        self.assertEqual(topic, "رافعة")
