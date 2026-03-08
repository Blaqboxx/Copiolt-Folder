# Init file for andi package
from pathlib import Path


__version__ = "0.3.0"


def get_version():
	"""Return the package version, preferring the VERSION file when available."""
	version_file = Path(__file__).resolve().parent / "VERSION"
	try:
		value = version_file.read_text(encoding="utf-8").strip()
		if value:
			return value
	except OSError:
		pass
	return __version__
