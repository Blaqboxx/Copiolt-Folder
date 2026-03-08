# Background tasks for Andi
import threading
import time
class TaskManager:
    def start_task(self, task_func):
        thread = threading.Thread(target=task_func)
        thread.start()
