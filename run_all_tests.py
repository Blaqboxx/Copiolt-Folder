import subprocess
import sys

TEST_SCRIPTS = [
    'web-scraper/examples.py',
    'web-scraper/scraper.py',
    'web-scraper/cli.py'
]

def run_script(script):
    print(f"\nRunning {script}...")
    try:
        result = subprocess.run([sys.executable, script], capture_output=True, text=True)
        print(result.stdout)
        if result.stderr:
            print("Errors:", result.stderr)
    except Exception as e:
        print(f"Failed to run {script}: {e}")

def main():
    for script in TEST_SCRIPTS:
        run_script(script)

if __name__ == "__main__":
    main()
