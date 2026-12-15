#!/bin/bash
# Run from a virtual environment with macos/requirements.txt and PyInstaller.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $(uname -s) != Darwin ]]; then
    echo "Build Open Dive on macOS 14 or newer." >&2
    exit 1
fi
arch=$(uname -m)
assets="$PWD/build/mac-resources"
mkdir -p "$assets/Licenses" dist
function fetch_verified() {
    local source=$1 dest=$2 digest=$3
    if [[ ! -f "$dest" ]]; then
        curl --fail --silent --show-error --location --retry 3 --max-time 240 "$source" -o "$dest.part"
        mv "$dest.part" "$dest"
    fi
    printf '%s  %s\n' "$digest" "$dest" | shasum -a 256 -c -
}
fetch_verified 'https://codeload.github.com/ggml-org/whisper.cpp/tar.gz/refs/tags/v1.9.6' \
    "$assets/whisper.tar.gz" 7ab15dc88022d2425ad94dcffd8abbf1b6d7018089b4e48d6b40780738e0b445
fetch_verified 'https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-tiny.en-q5_1.bin' \
    "$assets/tiny.en.bin" c77c5766f1cef09b6b7d47f21b546cbddd4157886b3b5d6d4f709e91e66c7c2b
fetch_verified 'https://raw.githubusercontent.com/openai/whisper/86098128c0b4f24f0e2aa2994de830614b474227/LICENSE' \
    "$assets/Licenses/Whisper.txt" b5d65a59060e68c4ff940e1eddfa6f94b2d68fdf58ed7f4dd57721c997e35e9d
fetch_verified 'https://raw.githubusercontent.com/tcltk/tcl/core-8-6-16/license.terms' \
    "$assets/Licenses/Tcl.txt" c0a69a2bfd757361ec7e6143973b103c90409316b49e9c88db26ad6388e79f16
fetch_verified 'https://raw.githubusercontent.com/tcltk/tk/core-8-6-16/license.terms' \
    "$assets/Licenses/Tk.txt" 2cde822b93ca16ae535c954b7dfe658b4ad10df2a193628d1b358f1765e8b198
fetch_verified 'https://raw.githubusercontent.com/ronaldoussoren/pyobjc/v13.1/pyobjc-core/License.txt' \
    "$assets/Licenses/PyObjC.txt" 0ca04b07928d4872b9d9bb22187ca0426dd8bfab08f26eada0999a71dc81aaff

tar -xzf "$assets/whisper.tar.gz" -C "$assets"
src="$assets/whisper.cpp-1.9.6"
cp "$src/LICENSE" "$assets/Licenses/whisper.cpp.txt"
cmake -S "$src" -B "$assets/cmake" -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_DEPLOYMENT_TARGET=14.0 \
    -DCMAKE_OSX_ARCHITECTURES="$arch" -DBUILD_SHARED_LIBS=OFF -DGGML_NATIVE=OFF \
    -DGGML_METAL=OFF -DGGML_OPENMP=OFF -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_SERVER=OFF
cmake --build "$assets/cmake" --target whisper-cli --parallel 3
cp "$assets/cmake/bin/whisper-cli" "$assets/whisper-cli"
python macos/resources.py
python -m PyInstaller --noconfirm --clean macos/OpenDive.spec
app="dist/Open Dive.app"
codesign --force --deep --sign - "$app"
codesign --verify --deep --strict --verbose=2 "$app"
lipo "$app/Contents/MacOS/Open Dive" -verify_arch "$arch"
archive="$PWD/dist/Open-Dive-macOS-$arch.zip"
ditto -c -k --sequesterRsrc --keepParent "$app" "$archive"

# Exercise the distributed archive, including symlinks, in a path with spaces.
check=$(mktemp -d)
trap 'rm -rf "$check"' EXIT
ditto -x -k "$archive" "$check"
codesign --verify --deep --strict "$check/Open Dive.app"
cd "$check"
"./Open Dive.app/Contents/MacOS/Open Dive" --self-test "$src/samples/jfk.wav"
shasum -a 256 "$archive"
