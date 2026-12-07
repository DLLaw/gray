# --- start AI code ---
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Read the function definition from your existing prime.gray file.
source = (ROOT / "test/final/prime.gray").read_text(encoding="utf-8")
function = source.split("print isPrime(", 1)[0]

inputs = ["2", "1021", "1023", "9", "3.14", "0", "-3", '"42"']

with tempfile.TemporaryDirectory() as directory:
    test_file = Path(directory) / "prime_test.gray"

    for value in inputs:
        test_file.write_text(
            function + f"\nprint isPrime({value});\n",
            encoding="utf-8",
        )

        print(f"\nInput: {value}", flush=True)
        subprocess.run(
            [sys.executable, str(ROOT / "src/gray.py"), str(test_file)]
        )
# --- end AI code ---