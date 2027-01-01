"""Control characters in a training import row are refused by line.

Hand calc: each row below carries one Cc character (NUL, BEL,
ESC, VT, DEL, BS) in one text field; every row is refused naming
Line 2, the field and the U+ code, and the record count stays 0.
A clean row with an Arabic topic, a tab inside the trainer name
and a newline inside the quoted evidence field imports whole:
count 1, evidence keeps both lines.
"""

from datetime import date

from tests.test_training_permits import TrainingPermitsBase


def row(
    rid="TR2240",
    topic="Crane",
    standard="1926.1427",
    trainer="T2240",
    kind="osha_calendar",
    expiry="2035-01-10",
    trigger="",
    trigger_date="",
    evidence="cert2240",
):
    return (
        f"{rid},W01,{topic},{standard},2030-01-10,{trainer},"
        f"{kind},{expiry},{trigger},{trigger_date},{evidence}\n"
    )


class TrainingControlCharsTests(TrainingPermitsBase):
    def setUp(self):
        super().setUp()
        # After the training day: one after today is refused.
        self.c.app.today_fn = lambda: date(2030, 2, 1)

    def count(self):
        return self.sql("SELECT COUNT(*) FROM training_records")[0][0]

    def test_control_characters_refused_by_line_nothing_imported(self):
        cases = [
            (row(rid="TR\x00A"), "record_id", "U+0000"),
            (row(topic="Cra\x07ne"), "topic", "U+0007"),
            (row(standard="1926\x1b[31m.1427"), "standard", "U+001B"),
            (row(trainer="T\x0b2240"), "trainer_or_evaluator", "U+000B"),
            (
                row(
                    kind="trigger",
                    expiry="",
                    trigger="near\x7fmiss",
                    trigger_date="2030-02-01",
                ),
                "trigger_event",
                "U+007F",
            ),
            (row(evidence="cert\x082240"), "evidence", "U+0008"),
        ]
        for text, field, code in cases:
            _s, _h, body = self.upload_training(text)
            self.assertIn("0 imported", body, field)
            self.assertIn("Line 2:", body, field)
            self.assertIn(field, body, field)
            self.assertIn(code, body, field)
            self.assertEqual(self.count(), 0, field)

    def test_clean_arabic_tab_and_newline_evidence_imports(self):
        text = (
            "TR2240-OK,W01,رافعة,1926.1427,2030-01-10,"
            '"T\t2240",osha_calendar,2035-01-10,,,"cert line one\n'
            'cert line two"\n'
        )
        _s, _h, body = self.upload_training(text)
        self.assertIn("1 imported", body)
        self.assertEqual(self.count(), 1)
        stored = self.sql("SELECT evidence FROM training_records")[0][0]
        self.assertIn("cert line one", stored)
        self.assertIn("cert line two", stored)
