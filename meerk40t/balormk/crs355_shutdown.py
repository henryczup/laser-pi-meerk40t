"""Best-effort controller commands, never evidence of optical safety."""

# StopExecute, DisableLaser, LaserSignalOff. Framing must never write GPIO.
OFF = ((31,), (2,), (14,))
MARK_OFF = OFF + ((0x21, 0),)


def _check_idle(send):
    # Same GetVersion status flags as the commissioning wait_idle checks.
    # This is a fresh controller query, not a gate or optical readback.
    words = send(7)
    if words is None or len(words) != 4:
        raise RuntimeError('Missing or malformed controller status')
    status = words[3]
    if not status & 0x20 or status & 0x04:
        raise RuntimeError(f'Controller not ready and idle (status {status:#06x})')


def require_off(send):
    """Only after identity and idle checks. Fail before further setup."""
    for command in OFF:
        send(*command)
    _check_idle(send)


def shutdown(send, *, marking=False, event=None):
    """Attempt every shutdown command before any potentially failing logging."""
    failures = []
    for command in MARK_OFF if marking else OFF:
        try:
            send(*command)
        except Exception as exc:
            failures.append((command[0], repr(exc)))
    # Never let a later idle response clear an earlier shutdown failure.
    if not failures:
        try:
            _check_idle(send)
        except Exception as exc:
            failures.append((7, repr(exc)))
    errors = [f'{op:#06x}: {error}' for op, error in failures]
    if event is not None:
        event('cleanup', errors=errors)
        for op, error in failures:
            event('cleanup_error', command=op, error=error)
    if errors:
        raise RuntimeError('Controller shutdown unconfirmed: ' + '; '.join(errors))
