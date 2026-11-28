"""Structural adapter gate; does not claim native compilation."""
from pathlib import Path
import sys
import tempfile
import shutil
import subprocess
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import jg132_beta3_stages as stages


def contract(source):
    base = source / 'submodules/TelegramUI/Components/StorageUsageScreen/Sources'
    chart = (base / 'PieChartComponent.swift').read_text()
    screen = (base / 'StorageUsageScreen.swift').read_text()
    if 'public final class JerkgramStorageOverviewView: UIView' in chart:
        adapter = chart.split('private final class JerkgramStorageOverviewComponent:', 1)[1]
        assert 'AnyComponent(PieChartComponent(' in adapter
        assert 'AnimatedTextComponent(' in adapter and 'StorageCategoriesComponent(' in adapter
        assert 'displayValue: fraction' in adapter and 'category.title' in adapter
    else:
        # The frozen historical stage remains independently reversible.
        assert 'public final class JerkgramStorageChartView: UIView' in chart
        adapter = chart.split('public final class JerkgramStorageChartView: UIView', 1)[1]
        assert 'ComponentView<Empty>()' in adapter and 'AnyComponent(PieChartComponent(' in adapter
        assert 'PieChartComponent.ChartData(items: items)' in adapter
    assert 'public final class JerkgramStorageClearProgressView: UIView' in screen
    wrapper = screen.split('public final class JerkgramStorageClearProgressView: UIView', 1)[1]
    assert 'StorageUsageClearProgressOverlayNode(presentationData: presentationData)' in wrapper
    assert 'override var isHidden' in wrapper and 'override func didMoveToWindow' in wrapper
    assert 'self.window != nil && !self.isHidden' in wrapper
    assert 'public func setProgress(_ progress: Float)' in wrapper
    assert 'self.animationNode.visibility = self.animationEnabled && displayAnimation' in screen
    assert 'width: 256, height: 256, playbackMode: .loop' in screen
    assert 'import ItemListUI' not in chart and 'import ItemListUI' not in screen


def gate():
    stage = 'settings2-storage-native-components'
    values = stages.manifest(stage)
    with tempfile.TemporaryDirectory(prefix='settings2-storage-components-') as folder:
        source = Path(folder)
        for name in values['owners']:
            target = source / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / 'work/swiftgram-src' / name, target)
        stages.apply_stage(source, stage)
        contract(source)
        stages.apply_stage(source, stage)
        subprocess.run(['git', 'apply', '--reverse', str(ROOT / 'patches' / (stage + '.patch'))], cwd=source, check=True)
        for name, row in values['owners'].items():
            assert stages.digest((source / name).read_bytes()) == row['before_sha256']
    print('PASS native component adapter structural/apply/reapply/reverse gate; native compilation unavailable')


if __name__ == '__main__':
    if len(sys.argv) > 1:
        contract(Path(sys.argv[1]))
    else:
        gate()
