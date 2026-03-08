import os
import logging

# Extended whitelist for file mutation
def is_allowed_file(path):
    # Only allow mutation in a specific directory for safety
    allowed_dir = os.path.abspath("./sandbox_files")
    abs_path = os.path.abspath(path)
    return abs_path.startswith(allowed_dir)

# Setup audit logging
logging.basicConfig(filename="file_mutation_audit.log", level=logging.INFO, format="%(asctime)s | %(message)s")

def create_file(path, content):
    if not is_allowed_file(path):
        logging.info(f"Blocked file creation: {path}")
        return f"File creation not allowed: {path}"
    with open(path, 'w') as f:
        f.write(content)
    logging.info(f"File created: {path}")
    return f"File created: {path}"

def modify_file(path, content):
    if not is_allowed_file(path):
        logging.info(f"Blocked file modification: {path}")
        return f"File modification not allowed: {path}"
    with open(path, 'a') as f:
        f.write(content)
    logging.info(f"File modified: {path}")
    return f"File modified: {path}"

def delete_file(path):
    if not is_allowed_file(path):
        logging.info(f"Blocked file deletion: {path}")
        return f"File deletion not allowed: {path}"
    try:
        os.remove(path)
        logging.info(f"File deleted: {path}")
        return f"File deleted: {path}"
    except Exception as e:
        logging.info(f"Failed to delete {path}: {e}")
        return f"Failed to delete {path}: {e}"

if __name__ == "__main__":
    os.makedirs("sandbox_files", exist_ok=True)
    test_path = "sandbox_files/test.txt"
    print(create_file(test_path, "Hello, world!\n"))
    print(modify_file(test_path, "Appended line.\n"))
    print(delete_file(test_path))
