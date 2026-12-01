"""Validate the historical localized export while allowing the new trainer."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from localized_sft.convert import sha
from localized_sft.editor import FORMAT
from localized_sft.prompt import ROOT
from scripts.sft_continuation import adapter_identity


def validate_export(data, adapter, output):
    manifest=json.loads((data/'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('response_format')!=FORMAT:
        raise ValueError('Expected the original localized multi-edit dataset')
    identity=adapter_identity(adapter,manifest,'Qwen/Qwen2.5-Coder-14B-Instruct',
        'aedcc2d42b622764e023cf882b6652e646b95671',output)
    previous=json.loads((Path(identity['path']).parent/'training-provenance.json').read_text(encoding='utf-8'))
    for relative,expected in manifest['implementation'].items():
        if sha(ROOT/relative)==expected:
            continue
        if relative=='scripts/train_safe_sft.py' and previous.get('training_code_sha256')==expected:
            continue  # The previous adapter was trained with this exact historical trainer.
        raise ValueError('Conversion/editor/prompt changed; cannot continue on this export: '+relative)
    for name,expected in manifest['files_sha256'].items():
        if sha(data/name)!=expected:
            raise ValueError('Converted export changed: '+name)


def main():
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--init-adapter',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args,_=parser.parse_known_args()
    validate_export(args.data,args.init_adapter,args.output)
    from scripts.train_safe_sft import main as train
    train()


if __name__=='__main__':main()
