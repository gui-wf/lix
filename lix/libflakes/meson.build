libflakes_generated_headers = []

subdir('expr')

# libflakes_setting_definitions = files(
#   # keep-sorted start
#   # keep-sorted end
# )
# libflakes_settings_header = custom_target(
#   command : [
#     python.full_path(),
#     '@SOURCE_ROOT@/lix/code-generation/build_settings.py',
#     '--kernel', host_machine.system(),
#     '--header', '@OUTPUT@',
#     '--experimental-features', '@SOURCE_ROOT@/lix/libutil/experimental-features',
#     '@INPUT@',
#   ],
#   input : libflakes_setting_definitions,
#   output : 'libflakes-settings.gen.inc',
#   install : true,
#   install_dir : includedir / 'lix/libflakes',
# )

builtin_definitions = files(
  # keep-sorted start
  'builtins/flakeRefToString.md',
  'builtins/getFlake.md',
  'builtins/parseFlakeRef.md',
  # keep-sorted end
)
builtins_gen = custom_target(
  command : [
    python.full_path(),
    '@SOURCE_ROOT@/lix/code-generation/build_builtins.py',
    '--header', '@OUTPUT0@',
    '--docs', '@OUTPUT1@',
    '--experimental-features', '@SOURCE_ROOT@/lix/libutil/experimental-features',
    '@INPUT@'
  ],
  input : builtin_definitions,
  output : [
    'register-builtins.gen.inc',
    'builtins.md',
  ],
)
register_builtins_header = builtins_gen[0]
builtins_md = builtins_gen[1]

libflakes_sources = files(
  # keep-sorted start
  'expr/config.cc',
  'expr/flake.cc',
  'expr/flakeref.cc',
  'expr/lockfile.cc',
  'init.cc',
  # keep-sorted end
)

libflakes_headers = files(
  # keep-sorted start
  'expr/flake.hh',
  'expr/flakeref.hh',
  'expr/lockfile.hh',
  'init.hh'
  # keep-sorted end
)

dependencies = [
  liblixutil,
  liblixstore,
  liblixfetchers,
  liblixexpr,
  boehm,
  boost,
  kj,
  nlohmann_json,
  toml11,
]

libflakes_temp = library(
  is_static ? 'lixflakes_temp' : 'lixflakes',
  libflakes_sources,
  # libflakes_settings_header,
  libflakes_generated_headers,
  register_builtins_header,
  dependencies : dependencies,
  # for shared.hh
  include_directories : [
    '../libmain',
  ],
  cpp_pch : cpp_pch,
  install : not is_static,
  # FIXME(Qyriad): is this right?
  install_rpath : libdir,
)
# FIXME: remove when https://git.lix.systems/lix-project/lix/issues/359 is fixed.
# FIXME: replace by prelink when https://github.com/mesonbuild/meson/pull/14846 is widely available.
if is_static
  libflakes_prelink = custom_target(
    'lixflakes-prelink',
    output : 'lixflakes-prelink.o',
    input : libflakes_temp,
    command : [
      cxx.cmd_array(),
      '-r',
      '-o',
      '@OUTPUT@',
      is_darwin ? '-Wl,-force_load' : '-Wl,--whole-archive',
      '@INPUT@',
    ],
  )
  libflakes = library(
    'lixflakes',
    [libflakes_prelink],
    dependencies : dependencies,
    install : true,
  )
else
  libflakes = libflakes_temp
endif

install_headers(
  libflakes_headers,
  subdir : 'lix/libflakes',
  preserve_path : true,
)

liblixflakes = declare_dependency(
  include_directories : include_directories('../..'),
  # sources : libflakes_settings_header,
  dependencies : [
    liblixutil,
    liblixexpr,
    liblixfetchers,
    boehm,
    boost,
    kj,
  ],
  link_with : libflakes,
)

meson.override_dependency('lix-flakes', liblixflakes)

# FIXME: not using the pkg-config module because it creates way too many deps
# while meson migration is in progress, and we want to not include boost here
configure_file(
  input : 'lix-flakes.pc.in',
  output : 'lix-flakes.pc',
  install_dir : libdir / 'pkgconfig',
  configuration : {
    'prefix' : prefix,
    'libdir' : libdir,
    'includedir' : includedir,
    'PACKAGE_VERSION' : meson.project_version(),
    'BOEHM_IF_FOUND' : boehm.found() ? 'bdw-gc' : '',
  },
)
