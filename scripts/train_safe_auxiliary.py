"""Train the mixed export from the base model, with the existing assistant-only trainer."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from auxiliary_sft.build import ROOT, sha


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--init-adapter')
    args, _ = parser.parse_known_args()
    if args.init_adapter:
        raise ValueError('This experiment starts from the base model, not a previous adapter')
    manifest = json.loads((args.data / 'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('dataset_type') != 'safe-multiedit-plus-smt-aux-v1':
        raise ValueError('Expected the mixed repair/matching/instantiation dataset')
    if manifest['generation'].get('limit_per_split'):
        raise ValueError('Pilot dataset: build the full export before training')
    for name, expected in manifest['files_sha256'].items():
        if sha(args.data / name) != expected:
            raise ValueError('Dataset changed: ' + name)
    for name, expected in manifest['implementation'].items():
        if sha(ROOT / name) != expected:
            raise ValueError('Implementation changed since export: ' + name)
    from scripts.train_safe_sft import main as train
    train()


if __name__ == '__main__': main()
