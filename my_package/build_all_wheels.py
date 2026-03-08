import os
import subprocess
import sys
from pathlib import Path

# Folder containing this script
BASE_DIR = Path(__file__).parent.resolve()

# Detect Python installations via Windows launcher
def get_python_versions():
    try:
        output = subprocess.check_output(["py", "-0"], text=True)
        versions = []
        for line in output.splitlines():
            if "-" in line:
                version = line.strip().split("-")[1]
                versions.append(version)
        return versions
    except Exception as e:
        print("Error detecting Python versions:", e)
        sys.exit(1)

def build_for_version(version):
    print(f"\n🔨 Building for Python {version}...")
    subprocess.run(
        ["py", f"-{version}", "-m", "pip", "install", "--upgrade", "build", "wheel", "setuptools"],
        check=True
    )
    subprocess.run(
        ["py", f"-{version}", "-m", "build", "--wheel"],
        cwd=BASE_DIR,
        check=True
    )

def main():
    versions = get_python_versions()
    if not versions:
        print("No Python versions detected.")
        return
    print("Detected Python versions:", versions)
    for version in versions:
        build_for_version(version)
    print("\n✅ All wheels built successfully.")
    print("Check the 'dist/' folder.")

if __name__ == "__main__":
    main()
