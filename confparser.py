import tomllib
from backupus import BACKUP_MODULES
import logging

logging.basicConfig()
log = logging.getLogger(__name__)
log.setLevel(logging.DEBUG)


def main():
    config = "./config.toml"
    with open(config, "rb") as fd:
        data = tomllib.load(fd)
    print(data)
    for section in data.keys():
        if "module" not in data[section]:
            raise ValueError(f"'module' key is mandatory in {section}")
        requested_module = data[section]["module"]

        print(f"Section: {section}")
        print(f"Module: {requested_module}")
        print(f"Available: {BACKUP_MODULES}")
        try:
            for module in BACKUP_MODULES:
                if module.__name__ == requested_module:
                    instance = module.parse_from_toml(data[section])
                    for backup in instance.get_current_backups():
                        print(f"Backup: {backup.name}")
        except Exception as e:
            log.error(f"Error while parsing '{config}' section '{section}': {e}")
            raise


if __name__ == "__main__":
    main()
