import json
import logging


class RequestFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "level": record.levelname,
                "event": record.getMessage(),
                "request_id": record.request_id,
                "status": record.status,
                "duration_ms": record.duration_ms,
            }
        )


def request_logger(level: str) -> logging.Logger:
    logger = logging.Logger("vietfin.requests", level)
    handler = logging.StreamHandler()
    handler.setFormatter(RequestFormatter())
    logger.addHandler(handler)
    return logger
