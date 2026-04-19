# LLVM source-based coverage for Lix
run_target('coverage-report',
  command : [
    python, meson.project_source_root() / 'tests/coverage/coverage-report.py',
    '--profraw-dir', coverage_profraw_dir,
    '--out-dir', meson.project_build_root() / 'meson-logs/coverage',
    '--source-root', meson.project_source_root(),
    '--llvm-profdata', llvm_profdata.full_path(),
    '--llvm-cov', llvm_cov.full_path(),
    coverage_objects,
  ],
)
