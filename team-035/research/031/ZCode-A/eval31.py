"""031 ZCode-A · eval wrapper: reuse eval30 implementation with independent cache/output dir."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
sys.path.insert(0, str(D / "030" / "ZCode-A"))
import eval30  # noqa: E402

eval30.HERE = HERE  # type: ignore  (cache = 031/ZCode-A/evalcache, outdir = 031/ZCode-A)

if __name__ == "__main__":
    eval30.main()
