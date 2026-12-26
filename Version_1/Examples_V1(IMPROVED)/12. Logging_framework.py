import threading
from abc import ABC, abstractmethod
from concurrent.futures.thread import ThreadPoolExecutor
from datetime import datetime
from enum import IntEnum
from typing import Optional, List


class LogLevel(IntEnum):
    DEBUG = 1
    INFO = 2
    WARN = 3
    ERROR = 4
    FATAL = 5

class LogMessage:
    def __init__(self, level: LogLevel, logger_name: str, message: str):
        self.level = level
        self.timestamp = datetime.now()
        self.logger_name = logger_name
        self.message = message
        self.thread_name = threading.current_thread().name

class LogFormatter(ABC):
    @abstractmethod
    def format(self, log_message: LogMessage):
        pass

class SimpleTextFormatter(LogFormatter):
    def format(self, log_message: LogMessage):
        timestamp = log_message.timestamp.strftime("%Y-%m-%d %H:%M:%S")

        return (
            f"{timestamp} "
            f"[{log_message.thread_name}] "
            f"{log_message.level.name} - "
            f"{log_message.logger_name}: "
            f"{log_message.message}"
        )

class LogAppender(ABC):
    def __init__(self, formatter: Optional[LogFormatter] = None):
        self.formatter = formatter or SimpleTextFormatter()

    def set_formatter(self, formatter: LogFormatter):
        self.formatter = formatter

    def append(self, log_message: LogMessage):
        pass

    def close(self):
        pass

class ConsoleAppender(LogAppender):
    def append(self, log_message: LogMessage):
        print(self.formatter.format(log_message))

    def close(self):
        pass

class FileAppender(LogAppender):
    def __init__(self, file_path: str, formatter: Optional[LogFormatter] = None):
        super().__init__(formatter)
        self._file = open(file_path, "a")
        self._lock = threading.Lock()

    def append(self, log_message: LogMessage):
        formatted_message = self.formatter.format(log_message)
        with self._lock:
            self._file.write(formatted_message + "\n")
            self._file.flush()

    def close(self):
        with self._lock:
            if not self._file.closed:
                self._file.close()

class DatabaseAppender(LogAppender):
    def __init__(self, formatter: Optional[LogFormatter] = None):
        super().__init__(formatter)
        self._records: List[str] = []
        self._lock = threading.Lock()

    def append(self, log_message: LogMessage):
        record = self.formatter.format(log_message)

        with self._lock:
            self._records.append(record)

    def get_records(self) -> List[str]:
        with self._lock:
            return self._records.copy()

    def close(self):
        pass

# 9. AsyncLogProcessor
# Active Object style:
# The caller submits log messages, and a background worker
# performs the actual appender operations.
class AsyncLogProcessor:
    def __init__(self):
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._stopped = False
        self._lock = threading.Lock()

    def process(self, log_message: LogMessage, appenders: List[LogAppender]):
        with self._lock:
            if self._stopped:
                return

            self._executor.submit(self._append_to_all, log_message,
                list(appenders))

    def _append_to_all(self, log_message: LogMessage, appenders: List[LogAppender]):
        for appender in appenders:
            appender.append(log_message)

    def stop(self):
        with self._lock:
            if self._stopped:
                return

            self._stopped = True

        # Wait for already submitted logging tasks to finish.
        self._executor.shutdown(wait=True)



# ----------------------------------------------------------------------------
# 10. Logger
#
# Responsibilities:
# 1. Log-level filtering.
# 2. Maintain parent-child hierarchy.
# 3. Maintain appenders.
# 4. Propagate logs to parent appenders.
# ----------------------------------------------------------------------------

class Logger:

    def __init__(
        self,
        name: str,
        processor: AsyncLogProcessor,
        parent: Optional["Logger"] = None
    ):
        self.name = name
        self.parent = parent
        self.processor = processor

        # None means inherit level from parent.
        self.level: Optional[LogLevel] = None

        self.appenders: List[LogAppender] = []

        self._lock = threading.Lock()

    # Configure the logger's own level.
    def set_level(self, level: Optional[LogLevel]):
        with self._lock:
            self.level = level

    # Find the nearest explicitly configured level.
    def get_effective_level(self) -> LogLevel:

        current = self

        while current is not None:

            with current._lock:
                level = current.level

            if level is not None:
                return level

            current = current.parent

        # Default level if no ancestor has configured a level.
        return LogLevel.DEBUG

    # Register an appender with this logger.
    def add_appender(self, appender: LogAppender):

        with self._lock:
            self.appenders.append(appender)

    # Return a copy to avoid exposing the internal list.
    def get_appenders(self) -> List[LogAppender]:

        with self._lock:
            return self.appenders.copy()

    # Collect appenders from this logger and all its parents.
    # Propagation is always enabled in this simplified design.
    def _collect_appenders(self) -> List[LogAppender]:

        appenders = self.get_appenders()

        if self.parent is not None:
            appenders.extend(self.parent._collect_appenders())

        return appenders

    # Main logging method.
    def log(self, level: LogLevel, message: str):

        # Step 1: Apply effective log-level filtering.
        if level < self.get_effective_level():
            return

        # Step 2: Create the log message.
        log_message = LogMessage(
            level,
            self.name,
            message
        )

        # Step 3: Collect appenders from the hierarchy.
        appenders = self._collect_appenders()

        # Step 4: Submit the message for asynchronous processing.
        if appenders:
            self.processor.process(log_message, appenders)

    # Convenience methods.
    def debug(self, message: str):
        self.log(LogLevel.DEBUG, message)

    def info(self, message: str):
        self.log(LogLevel.INFO, message)

    def warn(self, message: str):
        self.log(LogLevel.WARN, message)

    def error(self, message: str):
        self.log(LogLevel.ERROR, message)

    def fatal(self, message: str):
        self.log(LogLevel.FATAL, message)


# ----------------------------------------------------------------------------
# 11. LogManager
#
# Facade:
# 1. Maintains logger registry.
# 2. Creates loggers and their parent hierarchy.
# 3. Provides root logger.
# 4. Manages shared AsyncLogProcessor lifecycle.
#
# Singleton removed.
# ----------------------------------------------------------------------------

class LogManager:

    def __init__(self):

        self._lock = threading.Lock()

        # One shared processor for all loggers.
        self._processor = AsyncLogProcessor()

        # Root logger has no parent.
        self._root_logger = Logger(
            name="root",
            processor=self._processor
        )

        self._loggers = {
            "root": self._root_logger
        }

    def get_root_logger(self) -> Logger:
        return self._root_logger

    # Return existing logger or create a new one.
    def get_logger(self, name: str) -> Logger:

        with self._lock:

            if name in self._loggers:
                return self._loggers[name]

            return self._create_logger(name)

    # Recursively create missing parent loggers.
    def _create_logger(self, name: str) -> Logger:

        if "." in name:

            parent_name, _ = name.rsplit(".", 1)

            parent = self._loggers.get(parent_name)

            if parent is None:
                parent = self._create_logger(parent_name)

        else:
            parent = self._root_logger

        logger = Logger(
            name=name,
            processor=self._processor,
            parent=parent
        )

        self._loggers[name] = logger

        return logger

    # Stop processor and close all appenders.
    def shutdown(self):

        # Wait for pending logging tasks to finish.
        self._processor.stop()

        # Avoid closing the same appender more than once.
        closed_ids = set()

        for logger in self._loggers.values():

            for appender in logger.get_appenders():

                if id(appender) not in closed_ids:
                    appender.close()
                    closed_ids.add(id(appender))

        print("LogManager shut down.")


# ----------------------------------------------------------------------------
# 12. Demo
# ----------------------------------------------------------------------------

def main():

    log_manager = LogManager()

    # Configure root logger.
    root_logger = log_manager.get_root_logger()

    root_logger.set_level(LogLevel.INFO)
    root_logger.add_appender(ConsoleAppender())

    # Create child loggers.
    main_logger = log_manager.get_logger("com.example.Main")

    db_logger = log_manager.get_logger("com.example.db")

    service_logger = log_manager.get_logger(
        "com.example.service.UserService"
    )

    # Service logger overrides inherited INFO level.
    service_logger.set_level(LogLevel.DEBUG)

    # Service logger has its own file appender.
    service_logger.add_appender(
        FileAppender("service.log")
    )

    # Basic logging.
    main_logger.info("Application starting")

    db_logger.warn("Database connection pool running low")

    service_logger.debug("Fetching user profile")

    # DEBUG is filtered because main_logger inherits INFO.
    main_logger.debug("This message will not be logged")

    # Service logger accepts DEBUG because it overrides the level.
    service_logger.debug("This DEBUG message will be logged")

    # Demonstrate concurrent logging.
    def worker(worker_id: int):

        for i in range(3):
            service_logger.info(
                f"Worker {worker_id} processing item {i}"
            )

    threads = [
        threading.Thread(target=worker, args=(i,))
        for i in range(3)
    ]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join()

    # Change root level.
    root_logger.set_level(LogLevel.DEBUG)

    main_logger.debug("DEBUG is now enabled for main logger")

    # Drain pending logs and close appenders.
    log_manager.shutdown()


if __name__ == "__main__":
    main()