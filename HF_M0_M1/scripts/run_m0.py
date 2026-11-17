"""Create the M0 database by migrating existing predictions only."""

try:
    from .migrate_m0_data import main
except ImportError:  # Direct execution from the scripts directory.
    from migrate_m0_data import main


if __name__ == "__main__":
    main()

