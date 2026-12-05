"""CPU-only validation for starting a new training stage from a saved adapter."""
import hashlib
import json
from pathlib import Path


def adapter_identity(path, dataset_manifest, model, revision, output):
    path = Path(path).resolve()
    if (path/'adapter').is_dir():
        path = path/'adapter'
    parent = path.parent
    output = Path(output).resolve()
    if output == parent or output.is_relative_to(parent):
        raise ValueError('Continuation output must be outside the original training directory')
    provenance_path = parent/'training-provenance.json'
    if not provenance_path.is_file():
        raise ValueError('Expected a final adapter beside training-provenance.json: '+str(path))
    previous = json.loads(provenance_path.read_text(encoding='utf-8'))
    if previous['model'] != model or previous['revision'] != revision:
        raise ValueError('Adapter uses a different base model/revision')
    if previous.get('smoke'):
        raise ValueError('Cannot continue from a smoke-test adapter')
    if previous['dataset_manifest']['files_sha256'] != dataset_manifest['files_sha256']:
        raise ValueError('Continuation must use the same frozen dataset/splits')
    files = [path/'adapter_config.json', path/'adapter_model.safetensors', provenance_path]
    if any(not p.is_file() for p in files):
        raise ValueError('Incomplete saved adapter/provenance')
    configuration = json.loads(files[0].read_text(encoding='utf-8'))
    if configuration.get('peft_type') != 'LORA':
        raise ValueError('Expected the existing LoRA adapter')
    return {'path':str(path), 'files_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
            'previous_epochs':previous.get('cumulative_epochs',previous['epochs'])}
