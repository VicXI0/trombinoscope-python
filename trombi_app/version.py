import tomllib

from .paths import ROOT_DIR


def get_version() -> str:
    try:
        with open(ROOT_DIR / "pyproject.toml", "rb") as f:
            return tomllib.load(f)["project"]["version"]
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return "inconnue"
