"""Best-effort controller commands, never evidence of optical safety."""

# StopExecute, DisableLaser, LaserSignalOff. Framing must never write GPIO.
OFF = ((31,), (2,), (14,))
MARK_OFF = OFF + ((0x21, 0),)


def require_off(send):
    """Only after identity and idle checks. Fail before further setup."""
    for command in OFF:
        send(*command)


def shutdown(send, *, marking=False, event=None):
    """Attempt every shutdown command before any potentially failing logging."""
    failures = []
    for command in MARK_OFF if marking else OFF:
        try:
            send(*command)
        except Exception as exc:
            failures.append((command[0], repr(exc)))
    errors = [f'{op:#06x}: {error}' for op, error in failures]
    if event is not None:
        event('cleanup', errors=errors)
        for op, error in failures:
            event('cleanup_error', command=op, error=error)
    if errors:
        raise RuntimeError('Controller shutdown unconfirmed: ' + '; '.join(errors))
