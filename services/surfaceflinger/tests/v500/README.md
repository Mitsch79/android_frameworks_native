# Display timing on 32-bit Android

Run `python3 -B services/surfaceflinger/tests/v500/test_display_stats.py` from the repository root on Linux x86-64 with Python 3 and g++ or clang++. The host test uses no Android headers or multilib runtime. Set `CXX` to a different compiler executable as needed.

The check evaluates the current body of `SurfaceComposerAIDL::getDisplayStats` in a C++17 constant expression under ILP32 and LP64. The native fields come from the UI header. The test verifies both AIDL field declarations and models their generated signed 64-bit C++ fields. It covers timestamps before and after the signed and unsigned 32-bit limits, long uptimes, both fields and failed calls. Two negative controls require the compiler to reject narrowing either output field on ILP32.

When merging LineageOS changes, preserve the full nanosecond values sent to the client. If the interface is refactored, update the adapter harness alongside the merge. The checks use the source in the checkout with no specific commit ID required. Build the actual ARM target after a merge. Testing Binder transport, playback timing and display presentation still requires a device.
