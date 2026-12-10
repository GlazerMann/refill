"""Record accepted page jobs and read a single backend snapshot per request."""

import logging

from celery import Task, states
from kombu.exceptions import EncodeError, SerializerNotInstalled
from kombu.utils.uuid import uuid

logger = logging.getLogger(__name__)


class TrackedPageTask(Task):
    def apply_async(self, args=None, kwargs=None, task_id=None, **options):
        # Run Celery's argument check before writing a result record.
        check_arguments = getattr(self, "__header__", None)
        if self.typing and check_arguments is not None:
            check_arguments(*(args or ()), **(kwargs or {}))

        generated_id = not task_id
        task_id = task_id or uuid()
        # Register before publishing so a fast worker cannot be overwritten by
        # our PENDING record. The Celery backend expires it with other results.
        current = self.backend.get_task_meta(task_id)
        registered = current["status"] == states.PENDING and "task_id" not in current
        if registered:
            self.backend.store_result(task_id, None, states.PENDING)
        try:
            return super().apply_async(args, kwargs, task_id=task_id, **options)
        except (EncodeError, SerializerNotInstalled):
            # Eager execution and sent-event publication can also raise a
            # serialization error after the task has been run or published.
            config = self.app.conf
            if (
                generated_id
                and registered
                and not config.task_always_eager
                and not config.task_send_sent_event
            ):
                try:
                    current = self.backend.get_task_meta(task_id, cache=False)
                    if current["status"] == states.PENDING:
                        self.backend.forget(task_id)
                except Exception:
                    logger.exception("Could not clear pending page task %s", task_id)
            raise


def task_snapshot(result):
    metadata = result.backend.get_task_meta(result.id)
    state = metadata["status"]
    if state == states.PENDING and metadata.get("task_id") != result.id:
        return None
    return state, metadata.get("result")
