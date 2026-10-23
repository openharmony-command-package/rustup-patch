#!/usr/bin/env python3
import os
from pathlib import Path
import sys

arch, *args = sys.argv[1:]
cxx = arch.endswith("-cxx")
arch = arch.removesuffix("-cxx")
sdk = Path(
    os.environ.get(
        "OHOS_NDK_HOME", "/Applications/DevEco-Studio.app/Contents/sdk/default/openharmony/native"
    )
)
if (sdk / "native").is_dir():
    sdk = sdk / "native"
triple = {"arm64": "aarch64-linux-ohos", "armv7a": "arm-linux-ohos", "x86_64": "x86_64-linux-ohos"}[
    arch
]
flags = ["--target=" + triple, "--sysroot=" + str(sdk / "sysroot"), "-D__MUSL__"]
if arch == "armv7a":
    flags += ["-march=armv7-a", "-mfloat-abi=softfp", "-mfpu=vfpv3", "-mthumb"]
host_llvm = Path(os.environ.get("OHOS_HOST_LLVM", "/opt/homebrew/opt/llvm"))
driver = host_llvm / "bin" / ("clang++" if cxx else "clang")
if not driver.is_file():
    driver = sdk / "llvm/bin" / ("clang++" if cxx else "clang")
resource = next((sdk / "llvm/lib/clang").glob("*/lib/" + triple)).parent.parent
if cxx:
    flags += ["-nostdinc++", "-isystem", str(sdk / "llvm/include/libcxx-ohos/include/c++/v1")]
if not any(x in args for x in ("-c", "-S", "-E", "-fsyntax-only")):
    lld = host_llvm / "bin/ld.lld"
    if not lld.is_file():
        lld = sdk / "llvm/bin/ld.lld"
    flags += [
        "--ld-path=" + str(lld),
        "-resource-dir=" + str(resource),
        "-B" + str(resource / "lib" / triple),
        "-L" + str(sdk / "llvm/lib" / triple),
        "--rtlib=compiler-rt",
        "-Wl,-rpath,$ORIGIN/../lib",
    ]
    if cxx:
        args += ["-lc++", "-lc++abi", str(sdk / "llvm/lib" / triple / "libunwind.a")]
args = [x for x in args if x != "-latomic"]
os.execv(driver, [str(driver), *flags, *args])
