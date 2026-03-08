import sys
import pkg_resources

REQUIRED_PACKAGES = [
    'requests',
    'beautifulsoup4',
    'lxml',
    'openpyxl'
]

def check_python_version():
    print(f"Python version: {sys.version}")
    if sys.version_info < (3, 7):
        print("Warning: Python 3.7 or higher is recommended.")

def check_packages():
    missing = []
    for pkg in REQUIRED_PACKAGES:
        try:
            pkg_resources.get_distribution(pkg)
            print(f"Package '{pkg}' is installed.")
        except pkg_resources.DistributionNotFound:
            print(f"Package '{pkg}' is NOT installed.")
            missing.append(pkg)
    if missing:
        print("Missing packages:", ', '.join(missing))
    else:
        print("All required packages are installed.")

if __name__ == "__main__":
    check_python_version()
    check_packages()
