#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the real display stats adapter under ILP32 and LP64 without a device.

The compiler evaluates the extracted C++ method body with small service and
Binder doubles. This checks the conversion and error path, not IPC or scanout.
Only a C++17 compiler with -m32 and -m64 is needed. No multilib runtime.
"""
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]


def body_of(source, declaration):
    match, = re.finditer(declaration + r"\s*\{", source)
    start = match.end()
    level = 1
    for i in range(start, len(source)):
        level += (source[i] == "{") - (source[i] == "}")
        if level == 0:
            return source[start:i]
    raise ValueError(f"Unclosed block at {declaration}")


def program():
    source = (ROOT / 'services/surfaceflinger/SurfaceFlinger.cpp').read_text()
    aidl = (ROOT / 'libs/gui/aidl/android/gui/DisplayStatInfo.aidl').read_text()
    hdr = (ROOT / 'libs/ui/include/ui/DisplayStatInfo.h').read_text()
    parcel = body_of(aidl, r"parcelable\s+DisplayStatInfo")
    native = body_of(hdr, r"struct\s+DisplayStatInfo")
    for field in ('vsyncTime', 'vsyncPeriod'):
        if not re.search(r'\blong\s+' + field + r'\s*;', parcel):
            raise ValueError(f'Check AIDL field width for {field}')
        if not re.search(r'\bnsecs_t\s+' + field + r'\b', native):
            raise ValueError(f'Check native field type for {field}')
    body = body_of(source, r"SurfaceComposerAIDL::getDisplayStats\s*\([^)]*\)")
    return """
using nsecs_t = long long;
using status_t = int;
constexpr int NO_ERROR = 0;
constexpr int binderStatusFromStatusT(int status) { return status; }
struct DisplayStatInfo { """ + native + """ };
struct Parcel { long long vsyncTime, vsyncPeriod; };
struct Service {
    DisplayStatInfo data;
    int status;
    constexpr int getDisplayStats(int display, DisplayStatInfo* out) const {
        *out = data;
        return display == 17 ? status : -1;
    }
};
constexpr int adapter(const Service* mFlinger, int display, Parcel* outStatInfo) {
""" + body + """
}
constexpr bool regression() {
    const long long ticks[] = {0, 1, 2147483647LL, 2147483648LL, 4294967295LL,
        4294967296LL, 4375250000000LL, 86400000000000LL, 9223372036854775807LL};
    const long long periods[] = {16666667, 33333333, 4294967299LL};
    for (auto tick : ticks) for (auto period : periods) {
        Service service{{tick, period}, NO_ERROR};
        Parcel out{-3, -4};
        if (adapter(&service, 17, &out) || out.vsyncTime != tick ||
            out.vsyncPeriod != period) return false;
        service.status = -22;
        out = {-3, -4};
        if (adapter(&service, 17, &out) != -22 ||
            out.vsyncTime != -3 || out.vsyncPeriod != -4) return false;
    }
    return true;
}
static_assert(sizeof(long)*8 == ABI_BITS, "unexpected data model");
static_assert(regression(), "V500_DISPLAY_STATS_REGRESSION");
"""


def compile_test(code, bits, negative=False):
    cmd = [os.environ.get('CXX', 'g++'), '-std=c++17', f'-m{bits}',
           f'-DABI_BITS={bits}', '-fsyntax-only', '-x', 'c++', '-']
    proc = subprocess.run(cmd, input=code, capture_output=True, text=True)
    if negative:
        if not proc.returncode or 'V500_DISPLAY_STATS_REGRESSION' not in proc.stderr:
            sys.exit('Failed to catch the original ARM32 narrowing regression')
    elif proc.returncode:
        sys.exit(proc.stderr)


if __name__ == '__main__':
    test = program()
    for abi in (32, 64):
        compile_test(test, abi)
    # Inject a truncation in the mock output independent of production syntax.
    for field in ('vsyncTime', 'vsyncPeriod'):
        broken = test.replace('long long vsyncTime, vsyncPeriod;',
                              'long long vsyncTime; long long vsyncPeriod;').replace(
                                  f'long long {field};', f'long {field};')
        compile_test(broken, 32, negative=True)
    print('Display stats passed: 108 cases across ILP32 and LP64, two negative controls.')
