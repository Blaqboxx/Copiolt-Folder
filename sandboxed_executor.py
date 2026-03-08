import subprocess
import os
import logging

# Allowed commands for sandbox
WHITELIST = {"ls", "cat", "mkdir", "touch"}

# Setup audit logging
logging.basicConfig(filename="sandbox_audit.log", level=logging.INFO, format="%(asctime)s | %(message)s")

def sandboxed_execute(command, args):
    if command not in WHITELIST:
        logging.info(f"Blocked command: {command} {args}")
        return f"Command '{command}' not allowed."
    try:
        # Run as nobody (simulate, actual chroot/user isolation requires OS support)
        result = subprocess.run([command] + args, capture_output=True, text=True, timeout=30)
        logging.info(f"Executed: {command} {args} | Output: {result.stdout.strip()} | Errors: {result.stderr.strip()}")
        return result.stdout.strip() or result.stderr.strip()
    except Exception as e:
        logging.info(f"Failed: {command} {args} | Exception: {e}")
        return f"Execution failed: {e}"

if __name__ == "__main__":
    # Example usage
    print(sandboxed_execute("ls", ["."]))
    print(sandboxed_execute("cat", ["nonexistent.txt"]))
    print(sandboxed_execute("rm", ["file.txt"]))  # Should be blocked
