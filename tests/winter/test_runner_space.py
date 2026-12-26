import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from winter_runner_space import DEVELOPER, GIB, POST_RESTORE, MINIMUM, TARGET, EXTRA, UNUSED, check_restored, prepare


class Space(unittest.TestCase):
    def setUp(self):
        self.env = dict(GITHUB_ACTIONS='true', RUNNER_ENVIRONMENT='github-hosted',
                        GITHUB_REPOSITORY='ghostbase-sg/jerkgram-telegram-builder',
                        GITHUB_REF='refs/heads/codex/winter-220', GITHUB_JOB='compile',
                        RUNNER_OS='macOS', DEVELOPER_DIR=str(DEVELOPER))
        self.released = []

    def test_denies_nonhosted_other_jobs_and_wrong_toolchain(self):
        for key in self.env:
            with self.assertRaises(RuntimeError):
                prepare(dict(self.env, **{key: 'other'}), lambda: 0, set(), lambda _: True, self.released.append)
        self.assertFalse(self.released)

    def test_stop_after_reaching_target(self):
        paths = [Path('/Applications') / name for name in UNUSED]
        self.assertNotIn(DEVELOPER.parents[1], paths)
        prepare(self.env, lambda: (41 + 16 * len(self.released)) * GIB,
                {paths[0]}, lambda _: True, self.released.append)
        self.assertEqual(self.released, [paths[1]])

    def test_low_space_and_no_eligible_paths(self):
        with self.assertRaises(RuntimeError):
            prepare(self.env, lambda: 41*GIB, set(), lambda _: False, self.released.append)
        self.assertFalse(self.released)

    def test_measured_budget_after_restore(self):
        self.assertEqual(POST_RESTORE, 17 * GIB)
        check_restored(19895308 * 1024)  # 215 restored the 214 snapshot.
        check_restored(POST_RESTORE)
        with self.assertRaises(RuntimeError):
            check_restored(POST_RESTORE - 1)

    def test_replay_measured_capacity_and_stop(self):
        old = [Path('/Applications') / name for name in UNUSED]
        actual = [44149837824, 47860621312, 51556601856, 55213862912]
        self.assertEqual(MINIMUM, 56 * GIB)
        self.assertEqual(TARGET, 57 * GIB)
        self.assertLess(actual[-1], MINIMUM)

        def measured():
            count = len(self.released)
            if count < len(actual):
                return actual[count]
            return actual[-1] + (count - len(old)) * (GIB // 2)

        prepare(self.env, measured, set(), lambda _: True, self.released.append)
        self.assertEqual(self.released, old + list(EXTRA[:12]))
        self.assertGreaterEqual(measured(), TARGET)
        self.assertLess(measured() - GIB // 2, TARGET)

    def test_extra_paths_and_reserve(self):
        self.assertTrue(all(path.parent in (Path('/Users/runner/.dotnet/sdk'), Path('/Applications'))
                            and '..' not in path.parts for path in EXTRA))
        self.assertFalse(any('Xcode' in str(path) for path in EXTRA))
        protected = {EXTRA[0], EXTRA[-1]}
        with self.assertRaises(RuntimeError):
            prepare(self.env, lambda: 55213862912, protected,
                    lambda p: p in EXTRA and p != EXTRA[1], self.released.append)
        self.assertEqual(self.released, list(EXTRA[2:-1]))

    def test_measured_218_reserve(self):
        actual = 37975424 * 1024
        setup = 59076984832 - 20105670656 - 36693972 * 1024
        self.assertGreaterEqual(MINIMUM - actual - setup, POST_RESTORE)
        for free in (MINIMUM - 1, MINIMUM):
            def attempt():
                prepare(self.env, lambda: free, set(), lambda _: False, self.released.append)
            if free < MINIMUM:
                with self.assertRaises(RuntimeError):
                    attempt()
            else:
                attempt()
        self.assertFalse(self.released)

    def test_full_219_reserve(self):
        # Pessimistic block rounding per entry, plus an extra GiB of setup.
        self.assertGreaterEqual(MINIMUM - 40229535051 - 4095 * 106871 - GIB, POST_RESTORE)

    def test_sufficient_space(self):
        prepare(self.env, lambda: 57*GIB, set(), lambda _: True, self.released.append)
        self.assertFalse(self.released)


if __name__ == '__main__':
    unittest.main()
