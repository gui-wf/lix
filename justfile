# https://just.systems/man/en/

# Remove `build/`
clean:
    rm -rf build

# `meson setup`
setup:
    meson setup build --prefix="$PWD/outputs/out"

# `meson compile`
build:
    meson compile -C build

# Alias for `just build`
compile:
    just build

# `meson install`
install:
    meson install -C build

# `meson test --print-errorlogs --quiet`
test *OPTIONS:
    meson test -C build --print-errorlogs --quiet {{ OPTIONS }}
