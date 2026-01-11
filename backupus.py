import logging
import os
from datetime import datetime, timezone, timedelta
from copy import copy
from collections import defaultdict

logging.basicConfig()
log = logging.getLogger("backupus")
log.setLevel(logging.DEBUG)

timestamp_template = "%Y-%m-%d-%H:%M:%S"
# timestamp = datetime.now(timezone.utc).strftime(timestamp_template)

# TODO:
# 1. objects for Backup and Retention - a pouzit je vsude misto poli


class Command:
    def __init__(self, command, args, time_limit=60):
        self.command = command
        self.args = args
        self.time_limit = time_limit


class Retention:
    def __init__(self, name, min_age: int):
        if min_age <= 0:
            raise ValueError(
                f"Incorrect value for max_age (must be positive): {max_age}"
            )
        self.name = name
        self.min_age = min_age


class Backup:
    pass


f = Retention(name="daily", min_age=86400)


class BTRFS_Snapshot:
    def __init__(self, src, dst_root, retentions, read_only=True):
        self.src = src
        self.dst_root = dst_root
        self.retentions = retentions
        self.read_only = read_only

    @property
    def commands(self):
        return [
            Command(
                "btrfs",
                "subvol snapshot -r".split()
                + [self.src]
                + [self.dst_root + "timestamp"],
                60,
            ),
        ]


def timestamp_from_name(name):
    # get datetime from string
    timestamp = datetime.strptime(name, timestamp_template)
    timestamp = timestamp.replace(tzinfo=timezone.utc)
    return timestamp


def timestamp_to_name(dtime=None):
    # return standardized timestamp as string
    if dtime == None:
        timestamp = datetime.now(timezone.utc).strftime(timestamp_template)
    else:
        if not isinstance(dtime, datetime):
            raise ValueError(f"Invalid datetime: {dtime}")
        timestamp = dtime.strftime(timestamp_template)
    return timestamp


class Toucher:
    def __init__(self, dest_dir):
        self.dest_dir = dest_dir

    @property
    def commands(self):
        return [Command("/bin/touch", [self.dest_dir])]

    def get_current_backups(self) -> list[tuple[str, datetime]]:
        backups = []
        try:
            dirs = [x.path for x in os.scandir(self.dest_dir) if x.is_dir()]
        except Exception as e:
            log.fatal(f"Error while reading backup directory {self.dest_dir}: {e}")
            raise
        dirs.sort()
        for entry in dirs:
            backup = os.path.basename(entry)
            try:
                timestamp = timestamp_from_name(backup)
                # log.debug(f"found backup: {backup} ({timestamp})")
                backups.append((backup, timestamp))
            except ValueError as e:
                log.info(f"Ignoring unparsable entry: {entry} ({e})")

        return backups

    def create_fresh_backup(self):
        timestamp = timestamp_to_name()
        try:
            log.info(f"Creating new backup {timestamp}...")
            os.makedirs(self.dest_dir, exist_ok=True)
            os.mkdir(os.path.join(self.dest_dir, timestamp))
        except Exception as e:
            log.fatal(
                f"Error creating a new backup ({os.path.join(self.dest_dir, timestamp)}): {e}"
            )
            raise

    def delete_backup(self, backup):
        full_path = os.path.join(self.dest_dir, backup[0])
        try:
            log.info(f"Deleting {full_path}")
            os.rmdir(full_path)

        except Exception as e:
            log.error(f"Deleting of {full_path} failed: {e}")
            raise

    def retention_process(self):
        now = datetime.now(timezone.utc)
        log.debug(f"Now: {timestamp_to_name(now)}")
        retinfos = [
            (10, 3),
            (20, 3),
            (60, 3),
            (60 * 10, 3),
            (60 * 60, 3),
        ]  # (max_age, count)

        retinfos.sort()  # pripominka toho, ze budem potrebovat sortnout vsecky retention infos
        all_backups = self.get_current_backups()  # already sorted oldest -> newest
        retention_map = {}
        for retinfo in retinfos:
            age = retinfo[0]
            count = retinfo[1]
            buffer = []  # buffer of `count` backups as we see them fitting
            for backup in all_backups:
                # first backup is always the first candidate
                if not buffer:
                    # log.debug(f"{retinfo} - {backup[0]} accepted as start")
                    buffer.append(backup)
                # if we have item in the buffer we look for >=age distance from the last item in the buffer
                time_diff = (backup[1] - buffer[-1][1]).total_seconds()
                if time_diff >= age:
                    # log.debug(
                    #     f"{retinfo} - {backup[0]} fitting our schedule ({time_diff}>={age}), putting in buffer"
                    # )
                    buffer.append(backup)
                    if len(buffer) > count:
                        _ = buffer.pop(0)
                    # log.debug(f"{retinfo} - {_[0]} leaving buffer")
                # else:
                #   log.debug(
                #         f"{retinfo} - skipping {backup[0]}: too close for retention schedule {time_diff}<{age}"
                #    )
            retention_map[retinfo] = buffer

        # mapping backup name -> retention
        backup_map = {}
        for backup in all_backups:
            backup_map[backup[0]] = []
        for k, v in retention_map.items():
            log.debug(f"RTNMap: {k} -> {[_[0] for _ in v]}")
            for backup in v:
                backup_map[backup[0]].append(k)

        log.debug(f"Backup mapping:")
        for backup in all_backups:
            log.debug(f"\t {backup[0]}: {backup_map[backup[0]]}")

        backups_to_keep = [_ for _ in all_backups if backup_map[_[0]]]
        backups_to_delete = [_ for _ in all_backups if _ not in backups_to_keep]

        fresh_backup_needed = False
        if len(all_backups) == 0:
            fresh_backup_needed = True
        else:
            last_backup_age = now - all_backups[-1][1]
            log.debug(f"Last backup age: {last_backup_age}s")
            time_of_new_backup = all_backups[-1][1] + timedelta(seconds=retinfos[0][0])
            msg = f"Next backup: {time_of_new_backup} "
            if time_of_new_backup < now:
                msg += f"({(now-time_of_new_backup)}s overdue)"
            else:
                msg += f"(in {(time_of_new_backup-now)}s)"
            log.info(msg)
            if time_of_new_backup <= now:
                fresh_backup_needed = True

        return {
            "keep": backups_to_keep,
            "delete": backups_to_delete,
            "map": backup_map,
            "new_required": fresh_backup_needed,
        }

    def purge(self):
        log.info("Purging no longer needed backups...")
        retention_result = self.retention_process()
        for backup in retention_result["delete"]:
            self.delete_backup(backup)


def populate(dest_dir):
    interval = timedelta(seconds=27)
    count = 10000
    now = datetime.now(timezone.utc)
    log.info("Creating fake backups...")
    for i in range(count + 1):
        tstamp = now - interval * i
        bname = os.path.join(dest_dir, timestamp_to_name(tstamp))
        # log.debug(f"Creating fake backup {bname}")
        os.makedirs(bname, exist_ok=True)


# populate("./tmp")


class Task:
    def __init__(self, module_instance, retention: list[Retention]):
        self.module = module_instance
        self.retention = retention


s = Toucher("./tmp")
s.create_fresh_backup()
x = s.retention_process()
if x["new_required"]:
    s.create_fresh_backup()
# s.create_fresh_backup()
s.purge()
# s.get_current_backups()


class TaskExecutor:
    """Takes a defined tasks and runs all commands in there"""

    def __init__(self):
        pass

    def perform(self, task: Task):
        log.debug(f"Executing {task}")


# s = BTRFS_Snapshot(src="/btrfs/src", dst="/btrfs/dst")
exec = TaskExecutor()


t = Task(
    module_instance=s,
    retention=[
        Retention("Seconds test retention", min_age=1),
    ],
)
exec.perform(t)


"""
Task
 `- args: path, args, ... dalsi atributy
 `- creator: sada prikazu, ktere task vykona, vysledek predat validatorum nebo mit primo pevnou vazbu command/validator
 `- validator: jak se pozna, ze je task dokonceny uspesne
 `- destroyer: znici to, co task udelal (napr. odstrani stary backup)

"""

btrfs_snapshot_config = {
    "description": "btrfs snapshot",
    "dest": "/btrfs/home/snapshots",
    "src": "/btrfs/home/volumes/home",
    "commands": [
        {
            "description": "snapshot",
            "command": "btrfs subvol snapshot -r {src} {dest}",
        }
    ],
}

config = {
    "tasks": [
        {  # task, Task lepsi? Mit neco jako Task.args, pro backup treba Task.path
            "description": "daily /root snapshot",
            "commands": [
                {  # command
                    "cmd": "ls -la",  # mozna pole args?
                    "description": "command doing something",
                    "validators": [  # mozna lepsi mit Task.Validator
                        {
                            "name": "successful exit",
                            "callback": "ok_exit",
                        },
                    ],
                    "destroy": [
                        "rm -rf",
                        "something else",
                    ],  # nejspis lepsi mit Task.Destroyer
                },
            ],
            "retention": [
                {  # retention
                    "name": "daily",
                    "max_age": 86400,
                },
                {  # retention
                    "name": "weekly",
                    "max_age": 86400 * 7,
                },
            ],
        },
    ],
}
