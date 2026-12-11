"""Check the kernel's actual stack range predicate without starting a guest."""

from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("gcc"), "the kernel host compiler is required")
class UserBufferTests(unittest.TestCase):
    def test_stack_count_at_bounds(self):
        with TemporaryDirectory() as folder:
            run = Path(folder)
            source = run / "range_check.c"
            source.write_text('''
#include <assert.h>
#include "memory.h"
#include "user_abi.h"

int main(void)
{
    const uint64_t top = USER_STACK_TOP;
    assert(memory_user_stack_contains(top - 512, 512));
    assert(memory_user_stack_contains(top - 1024, 1024));
    assert(!memory_user_stack_contains(top - 512, 513));
    assert(memory_user_stack_contains(top, 0));
    assert(!memory_user_stack_contains(top, 1));
    assert(!memory_user_stack_contains(top + 1, 0));
    assert(!memory_user_stack_contains(USER_CODE_BASE, 512));
    assert(!memory_user_stack_contains(top - 512, SIZE_MAX));
    return 0;
}
''')
            runner = run / "check"
            subprocess.run(["gcc", "-std=c11", "-O2", "-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections",
                            "-I", str(ROOT / "kernel"), str(source), str(ROOT / "kernel/memory.c"), "-o", str(runner)],
                           check=True, timeout=15, capture_output=True)
            subprocess.run([runner], check=True, timeout=5)
