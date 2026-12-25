#!/usr/bin/env python3
"""Start the pinned capture browser with one combined disabled-feature switch."""
import os
import sys


def capture_flags(args):
    flags = []
    disabled = []
    prefix = '--disable-features='
    for arg in args:
        if arg.startswith(prefix):
            disabled.extend(arg.removeprefix(prefix).split(','))
        else:
            flags.append(arg)
    # These browser-owned services can make requests unrelated to the page.
    disabled.extend(('AimEnabled', 'AutofillServerCommunication'))
    return [*flags, prefix + ','.join(dict.fromkeys(disabled))]


if __name__ == '__main__':
    chromium = os.environ.pop('FORGE_CHROMIUM_EXECUTABLE')
    os.execv(chromium, [chromium, *capture_flags(sys.argv[1:])])
