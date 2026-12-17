import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().with_name(".env"))
bind = f"{os.environ['HOST']}:{int(os.environ['PORT'])}"
