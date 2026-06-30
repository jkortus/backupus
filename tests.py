import os
import sys
import unittest
import logging
from time import sleep
import backupus
from backupus import Backup, BackupModule, RetentionRule, timestamp_to_name
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

# ruff: noqa

logging.basicConfig()
log = logging.getLogger(__name__)
log.setLevel(logging.ERROR)
if os.environ.get("TEST_DEBUG") is not None:
    log.setLevel(logging.DEBUG)
    backupus.log.setLevel(logging.DEBUG)


class Dummy(BackupModule):

    def __init__(self, ret_rules: list[RetentionRule]):
        super().__init__(ret_rules=ret_rules)
        self.backups = []

    def get_current_backups(self) -> list[Backup]:
        return sorted(self.backups, key=lambda x: x.timestamp)

    def create_fresh_backup(self) -> None:
        now = datetime.now(timezone.utc)
        self.backups.append(
            Backup(
                name=timestamp_to_name(now),
                owner=self,
                timestamp=now,
            )
        )

    def delete_backup(self, backup: Backup) -> None:
        self.backups.pop(self.backups.index(backup))
        return


class BasicDummyModuleTests(unittest.TestCase):
    """Tests very basic logic of the class, creation, deletion,..."""

    def test_creation(self):
        rules = [RetentionRule(min_age=10, count=1)]
        module = Dummy(rules)
        self.assertEqual(len(module.get_current_backups()), 0)
        module.create_fresh_backup()
        self.assertEqual(len(module.get_current_backups()), 1)
        module.create_fresh_backup()
        self.assertEqual(len(module.get_current_backups()), 2)

    def test_deletion(self):
        rules = [RetentionRule(min_age=10, count=1)]
        module = Dummy(rules)
        module.create_fresh_backup()
        self.assertEqual(len(module.get_current_backups()), 1)
        backup = module.get_current_backups()[0]
        # object level delete call
        backup.delete()
        self.assertEqual(len(module.get_current_backups()), 0)
        module.create_fresh_backup()
        self.assertEqual(len(module.get_current_backups()), 1)
        # module level delete call
        module.delete_backup(module.get_current_backups()[0])
        self.assertEqual(len(module.get_current_backups()), 0)


class RetentionLogicTests(unittest.TestCase):
    """Tests retention logic"""

    def test_new_backup_required(self):
        min_age = 1
        rules = [RetentionRule(min_age=min_age, count=1)]
        module = Dummy(rules)
        log.debug("Empty backups")
        result = module.retention_process()
        self.assertLess(
            result.seconds_to_new_backup,
            0,
            "With no backups the seconds_to_new_backup must be less than 0",
        )
        log.debug("First backup")
        module.create_fresh_backup()
        self.assertEqual(len(module.get_current_backups()), 1)
        result = module.retention_process()
        self.assertTrue(
            0 < result.seconds_to_new_backup < min_age,
            f"time to new backup must be between 0 and min_age of the rule. Was: {result.seconds_to_new_backup}",
        )
        log.debug("Second backup, check new required")
        sleep(min_age)
        result = module.retention_process()
        self.assertLess(
            result.seconds_to_new_backup,
            0,
            "time for new backup, yet seconds_to_new_backup is still in the future",
        )
        log.debug("Second backup, create, new no longer required")
        module.create_fresh_backup()
        self.assertEqual(len(module.get_current_backups()), 2)
        result = module.retention_process()
        self.assertTrue(
            0 < result.seconds_to_new_backup < min_age,
            f"time to new backup must be between 0 and min_age of the rule. Was: {result.seconds_to_new_backup}",
        )

    def test_single_retention_rule_one_count(self):
        """test that single backup is always kept (last one standing)"""
        rules = [RetentionRule(min_age=1, count=1)]
        module = Dummy(rules)
        module.create_fresh_backup()
        result = module.retention_process()
        self.assertEqual(len(module.get_current_backups()), 1)
        self.assertEqual(len(result.backups_to_keep), 1)
        self.assertEqual(len(result.backups_to_delete), 0)
        sleep(rules[0].min_age)  # wee need to avoid the same name
        module.create_fresh_backup()
        result = module.retention_process()
        self.assertEqual(len(module.get_current_backups()), 2)
        self.assertEqual(len(result.backups_to_keep), 1)
        self.assertEqual(len(result.backups_to_delete), 1)
        # make sure the last one is the one that is kept
        self.assertIn(module.get_current_backups()[-1], result.backups_to_keep)

    def test_single_retention_rule_more_counts(self):
        """tests that the oldest not needed is discared and correct number of older is kept"""
        min_age = 1
        count = 2
        rules = [RetentionRule(min_age=min_age, count=count)]
        module = Dummy(rules)
        module.create_fresh_backup()
        result = module.retention_process()
        self.assertEqual(len(result.backups_to_keep), 1)
        sleep(min_age)
        module.create_fresh_backup()
        result = module.retention_process()
        self.assertEqual(len(result.backups_to_keep), 2)
        sleep(min_age)
        module.create_fresh_backup()
        result = module.retention_process()
        self.assertEqual(len(result.backups_to_keep), 2)
        self.assertEqual(len(result.backups_to_delete), 1)
        # check that the oldest one is deleted
        backups = sorted(module.get_current_backups(), key=lambda x: x.timestamp)
        for _ in backups[-count:]:
            self.assertIn(_, result.backups_to_keep)
        self.assertIn(backups[0], result.backups_to_delete)

    def test_single_rule_span_selection(self):
        """
        Tests that from multiple available snapshots
        the correct deterministic ones are selected
        """
        min_age = 10
        count = 3
        rules = [RetentionRule(min_age=min_age, count=count)]
        module = Dummy(rules)
        backups_total = count * 2
        # fix the date so the simulated test date is always the same
        fake_now = datetime(2026, 2, 9, 12, 0, 0, 0, timezone.utc)
        # pre-create snapshots
        orig_datetime = datetime
        for i in range(backups_total)[::-1]:
            timestamp = fake_now - timedelta(seconds=int(min_age / 2 * (i + 1)))
            with patch("__main__.datetime") as mock_date:
                mock_date.now.return_value = timestamp
                mock_date.side_effect = lambda *args, **kw: orig_datetime(*args, **kw)
                # need to patch isintance for the datetime object check in timestamp_to_name
                with patch("backupus.isinstance", return_value=True):
                    module.create_fresh_backup()
        self.assertTrue(
            # just make sure all are not the same datetime :)
            len(set([_.name for _ in module.get_current_backups()]))
            == backups_total
        )
        log.debug("Backups:")
        for _ in module.get_current_backups():
            log.debug(f"\t {_}")
        # now patch the datetime.now again and do retention run
        with patch("__main__.datetime") as mock_date:
            mock_date.now.return_value = fake_now
            mock_date.side_effect = lambda *args, **kw: datetime(*args, **kw)
            with patch("backupus.datetime") as mock_date_b:
                mock_date_b.now.return_value = fake_now
                mock_date_b.side_effect = lambda *args, **kw: orig_datetime(*args, **kw)
                with patch("backupus.isinstance", return_value=True):
                    result = module.retention_process()
        names_to_keep = [
            # half-interval timestamps shall be skipped, full ones should be kept
            # last one should be discarded also (:55)
            "2026-02-09-11:59:30",
            "2026-02-09-11:59:40",
            "2026-02-09-11:59:50",
        ]
        self.assertEqual(names_to_keep, [_.name for _ in result.backups_to_keep])
        # now create a new backup
        with patch("__main__.datetime") as mock_date:
            mock_date.now.return_value = fake_now
            mock_date.side_effect = lambda *args, **kw: orig_datetime(*args, **kw)
            # need to patch isintance for the datetime object check in timestamp_to_name
            with patch("backupus.isinstance", return_value=True):
                with patch("backupus.datetime") as mock_date_b:
                    mock_date_b.now.return_value = fake_now
                    mock_date_b.side_effect = lambda *args, **kw: orig_datetime(
                        *args, **kw
                    )
                    module.create_fresh_backup()

                    result = module.retention_process()
        names_to_keep = [
            # now the current newest backup should be accepted and the oldest one
            # no longer
            "2026-02-09-11:59:40",
            "2026-02-09-11:59:50",
            "2026-02-09-12:00:00",  # newest
        ]
        self.assertEqual(names_to_keep, [_.name for _ in result.backups_to_keep])


class AllowedTimesParsingTests(unittest.TestCase):
    def _now(self):
        """helper to return today with zero time values in local TZ"""
        return (
            datetime.now()
            .astimezone()
            .replace(hour=0, minute=0, second=0, microsecond=0)
        )

    def test_parse_valid_single_time_spec(self):
        """Test valid time specs parsing for a single entry"""
        dummy = Dummy(ret_rules=[RetentionRule(min_age=10, count=1)])
        now = self._now()
        time_specs = [
            # (string, expected datetime start, end)
            (
                "3",  # 03:00 -> 03:59:59
                (
                    now.replace(hour=3).astimezone(timezone.utc),
                    (
                        now.replace(hour=3) + timedelta(hours=1, microseconds=-1)
                    ).astimezone(timezone.utc),
                ),
            ),
            (
                "3-4",  # same as "3"
                (
                    now.replace(hour=3).astimezone(timezone.utc),
                    (
                        now.replace(hour=3) + timedelta(hours=1, microseconds=-1)
                    ).astimezone(timezone.utc),
                ),
            ),
            (
                "3:00-4",  # same as "3"
                (
                    now.replace(hour=3).astimezone(timezone.utc),
                    (
                        now.replace(hour=3) + timedelta(hours=1, microseconds=-1)
                    ).astimezone(timezone.utc),
                ),
            ),
            (
                "3-4:00",  # same as "3"
                (
                    now.replace(hour=3).astimezone(timezone.utc),
                    (
                        now.replace(hour=3) + timedelta(hours=1, microseconds=-1)
                    ).astimezone(timezone.utc),
                ),
            ),
            (
                "3:00-4:00",  # same as "3"
                (
                    now.replace(hour=3).astimezone(timezone.utc),
                    (
                        now.replace(hour=3) + timedelta(hours=1, microseconds=-1)
                    ).astimezone(timezone.utc),
                ),
            ),
            (
                "03:00-04:00",  # same as "3"
                (
                    now.replace(hour=3).astimezone(timezone.utc),
                    (
                        now.replace(hour=3) + timedelta(hours=1, microseconds=-1)
                    ).astimezone(timezone.utc),
                ),
            ),
            (
                "03:12-04:12",
                (
                    now.replace(hour=3, minute=12).astimezone(timezone.utc),
                    (
                        now.replace(hour=4, minute=12) + timedelta(microseconds=-1)
                    ).astimezone(timezone.utc),
                ),
            ),
        ]
        for ts in time_specs:
            log.debug(f"Testing time spec: {ts}")
            parsed = dummy._parse_local_time_specs(ts[0])[0]
            log.debug(f"Parsed: {parsed}")
            log.debug("\n" f"Parsed   start={parsed[0]}\n" f"Expected start={ts[1][0]}")
            log.debug("\n" f"Parsed   end={parsed[1]}\n" f"Expected end={ts[1][1]}")
            self.assertEqual(parsed, ts[1])

    def test_spec_end_before_start(self):
        """Tests case when end is before start"""
        dummy = Dummy(ret_rules=[RetentionRule(min_age=10, count=1)])
        orig_datetime = datetime

        def _parse_spec():
            """Helper for repeated calls"""
            with patch("__main__.datetime") as mock_date:
                # patch local datetime
                mock_date.now.return_value = now
                mock_date.side_effect = lambda *args, **kw: orig_datetime(*args, **kw)
                with patch("backupus.datetime") as mock_date2:
                    # and patch backupus datetime also
                    mock_date2.now.return_value = now
                    mock_date2.side_effect = lambda *args, **kw: orig_datetime(
                        *args, **kw
                    )
                    return dummy._parse_local_time_specs(spec)[0]

        spec = "22-02"
        now = self._now()  # midnight today

        log.debug("Pre interval")
        now = now.replace(hour=21)  # fake now at today@22:00
        # start at 23:00 today and end at 02:00 tomorrow
        parsed = _parse_spec()
        expected = (
            now.replace(hour=22).astimezone(timezone.utc),
            now.replace(hour=2).astimezone(timezone.utc)
            + timedelta(days=1, microseconds=-1),
        )
        log.debug(
            f"\nNow   : {now} == {now.astimezone(timezone.utc)}\nParsed: {parsed}\nExpect: {expected}"
        )
        self.assertEqual(parsed, expected)

        log.debug("Mid interval, pre-midnight")
        now = now.replace(hour=23)  # fake now at today@23
        # started at 22:00 today and end at 02:00 tomorrow
        parsed = _parse_spec()
        expected = (
            now.replace(hour=22).astimezone(timezone.utc),
            now.replace(hour=2).astimezone(timezone.utc)
            + timedelta(days=1, microseconds=-1),
        )
        log.debug(
            f"\nNow   : {now} == {now.astimezone(timezone.utc)}\nParsed: {parsed}\nExpect: {expected}"
        )
        self.assertEqual(parsed, expected)

        log.debug("Mid interval, post-midnight")
        now = now.replace(hour=1)  # fake now at today@01:00
        # started at 22:00 yesterday and end at 02:00 today
        parsed = _parse_spec()
        expected = (
            now.replace(hour=22).astimezone(timezone.utc) - timedelta(days=1),
            now.replace(hour=2).astimezone(timezone.utc) + timedelta(microseconds=-1),
        )
        log.debug(
            f"\nNow   : {now} == {now.astimezone(timezone.utc)}\nParsed: {parsed}\nExpect: {expected}"
        )
        self.assertEqual(parsed, expected)

        log.debug("Past interval")
        now = now.replace(hour=3)  # fake now at today@3:00
        # start at 22:00 today and end at 02:00 tomorrow
        parsed = _parse_spec()
        expected = (
            now.replace(hour=22).astimezone(timezone.utc),
            now.replace(hour=2).astimezone(timezone.utc)
            + timedelta(days=1, microseconds=-1),
        )
        log.debug(
            f"\nNow   : {now} == {now.astimezone(timezone.utc)}\nParsed: {parsed}\nExpect: {expected}"
        )
        self.assertEqual(parsed, expected)

    def test_parse_valid_time_specs(self):
        """Tests parsing of multiple valid entries"""
        dummy = Dummy(ret_rules=[RetentionRule(min_age=10, count=1)])
        now = self._now()
        specs = "3       ;4-5 ; 12: 33-15"  # spaces intentional
        parsed = dummy._parse_local_time_specs(specs)
        expected = [
            (
                now.replace(hour=3).astimezone(timezone.utc),
                (now.replace(hour=3) + timedelta(hours=1, microseconds=-1)).astimezone(
                    timezone.utc
                ),
            ),
            (
                now.replace(hour=4).astimezone(timezone.utc),
                (now.replace(hour=5) + timedelta(microseconds=-1)).astimezone(
                    timezone.utc
                ),
            ),
            (
                now.replace(hour=12, minute=33).astimezone(timezone.utc),
                (now.replace(hour=15) + timedelta(microseconds=-1)).astimezone(
                    timezone.utc
                ),
            ),
        ]
        self.assertEqual(parsed, expected)

    def test_parse_invalid_time_specs(self):
        dummy = Dummy(ret_rules=[RetentionRule(min_age=10, count=1)])
        invalid_specs = [
            "",  # empty
            ";;;",  # empty also
            "44",  # invalid hour
            "12-",  # unclosed range
            "33-11",  # invalid hour
            "12:94-13:44",  # invalid minutes
            #            "15-13",  # start > end
            #            "03-02:59",  # start > end
            "2:33",  # full hour spec with minutes
            "3-3",  # start == end
            "3-03:00",  # start == end
            "03:33-03:33",  # start == end
            "03:22:11-04",  # seconds not allowed
            "fsd",  # garbage
            "-",  # garbage, using split chars used internally
            "-:",  # garbage, using split chars used internally
        ]
        for spec in invalid_specs:
            log.debug(f"Testing invalid spec: {spec}")
            with self.assertRaises(ValueError, msg=f"'{spec}' not parsed as invalid."):
                dummy._parse_local_time_specs(spec)


if __name__ == "__main__":
    # let's be hacky and not include argparser :)
    if "--debug" in sys.argv:
        backupus.log.setLevel(logging.DEBUG)
        log.setLevel(logging.DEBUG)
        sys.argv.pop(sys.argv.index("--debug"))
    if os.environ.get("TEST_DEBUG") is not None:
        log.setLevel(logging.DEBUG)
        backupus.log.setLevel(logging.DEBUG)
    unittest.main()
