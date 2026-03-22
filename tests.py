import sys
import unittest
import logging
from time import sleep
import backupus
from backupus import Backup, BackupModule, RetentionRule, timestamp_to_name
from datetime import datetime, timezone, timedelta
from unittest.mock import patch


logging.basicConfig()
log = logging.getLogger(__name__)
log.setLevel(logging.ERROR)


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


if __name__ == "__main__":
    # let's be hacky and not include argparser :)
    if "--debug" in sys.argv:
        backupus.log.setLevel(logging.DEBUG)
        log.setLevel(logging.DEBUG)
        sys.argv.pop(sys.argv.index("--debug"))
    unittest.main()
