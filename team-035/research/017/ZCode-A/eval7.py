"""017 ZCode-A · evaluation wrapper: reuse the 015 evaluator into 017 outputs."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
V5 = D / "015" / "ZCode-A" / "trainpkg_v5"
for _p in (str(V5), str(D / "zcode-asr-007"), str(D / "zcode-gpu-006"), str(D / "zcode-gpu-005")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import eval5  # noqa: E402

eval5.HERE = HERE
if __name__ == "__main__":
    eval5.main()
