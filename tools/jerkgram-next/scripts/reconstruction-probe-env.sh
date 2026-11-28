# Source from the reconstruction checkout on the pinned macOS runner.
bazel=(build-input/bazel-9.2.0-darwin-arm64 --nosystem_rc --nohome_rc
  "--output_user_root=$RUNNER_TEMP/jerkgram-next-probes-bazel")
compile_flags=(-c dbg --xcode_version=27.1 --ios_minimum_os=15.0
  --platforms=@build_bazel_apple_support//platforms:ios_sim_arm64
  --cpu=ios_sim_arm64 --ios_multi_cpus=sim_arm64 --watchos_cpus=arm64_32
  --check_direct_dependencies=off --define=buildNumber=10000
  --remote_cache=)
