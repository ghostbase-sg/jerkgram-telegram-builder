import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from winter_runner_space import DEVELOPER, GIB, POST_RESTORE, UNUSED, check_restored, prepare


class Space(unittest.TestCase):
    def setUp(self):
        self.env = dict(GITHUB_ACTIONS='true', RUNNER_ENVIRONMENT='github-hosted',
                        GITHUB_REPOSITORY='ghostbase-sg/jerkgram-telegram-builder',
                        GITHUB_REF='refs/heads/codex/winter-215', GITHUB_JOB='compile',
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
        prepare(self.env, lambda: (41 + 14 * len(self.released)) * GIB,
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

    def test_sufficient_space(self):
        prepare(self.env, lambda: 56*GIB, set(), lambda _: True, self.released.append)
        self.assertFalse(self.released)


if __name__ == '__main__':
    unittest.main()
