"""Train the mixed export from the base model, with the existing assistant-only trainer."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from auxiliary_sft.preflight import validate


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--init-adapter')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--resume', type=Path)
    parser.add_argument('--check-only', action='store_true', help='CPU-only validation; no model, GPU, Z3 or tokenizer download')
    args, _ = parser.parse_known_args()
    if args.init_adapter:
        raise ValueError('This experiment starts from the base model, not a previous adapter')
    report = validate(args.data)
    if args.output and args.output.exists() and any(args.output.iterdir()) and not args.resume:
        raise ValueError('Output must be empty for a new training: ' + str(args.output))
    if args.resume:
        if not args.resume.is_dir() or not args.output or not (args.output / 'training-provenance.json').is_file():
            raise ValueError('Resume requires an existing checkpoint and output/training-provenance.json')
    print('SAFE auxiliary preflight: OK\n' + json.dumps(report, indent=2), flush=True)
    if args.check_only:
        return
    from scripts.train_safe_sft import main as train
    train()


if __name__ == '__main__': main()
