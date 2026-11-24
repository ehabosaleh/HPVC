"""Allow ``python -m middleware ...``."""
import sys

from middleware.cli import main


sys.exit(main())
