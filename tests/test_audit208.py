import os
import tempfile
import unittest

from siteward import store


class Audit208Test(unittest.TestCase):
    def test_audit_writes_row(self):
        fd, db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            c = store.connect(db)
            store.audit(c, "x", 1, "event", "detail")
            c.commit()
            self.assertEqual(
                [
                    tuple(r)
                    for r in c.execute(
                        "select entity,entity_id,event,detail from audit_log"
                    )
                ],
                [("x", "1", "event", "detail")],
            )
            c.close()
        finally:
            os.unlink(db)


if __name__ == "__main__":
    unittest.main()
