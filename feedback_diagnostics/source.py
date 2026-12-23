"""Read frozen inputs from a directory or ZIP without extracting solver traffic."""
import json
from pathlib import Path, PurePosixPath
import zipfile
import threading

from baseline.storage import digest


class Source:
    def __init__(self,path,legacy=False):
        self.path=Path(path).resolve();self.legacy=legacy;self.archive=None;self.lock=threading.Lock()
        if self.path.is_file():
            self.archive=zipfile.ZipFile(self.path)
            self.prefix='inputs/' if 'inputs/manifest.json' in self.archive.namelist() else ''
        else:
            if not (self.path/'manifest.json').exists() and (self.path/'inputs/manifest.json').exists():
                self.path=self.path/'inputs'
            self.prefix=''
        self.manifest_bytes=self.raw('manifest.json')
        self.manifest=json.loads(self.manifest_bytes)

    def raw(self,name):
        p=PurePosixPath(name)
        if p.is_absolute() or '..' in p.parts or '\\' in name:raise ValueError('Unsafe source path')
        if self.archive is not None:
            with self.lock:data=self.archive.read(self.prefix+name)
        else:
            path=self.path.joinpath(*p.parts).resolve()
            if not path.is_relative_to(self.path):raise ValueError('Source path escapes inputs')
            data=path.read_bytes()
        expected=getattr(self,'manifest',{}).get('files',{}).get(name)
        actual=digest(data.replace(b'\r\n',b'\n') if self.legacy else data)
        if expected and actual!=expected:raise ValueError('Frozen source changed: '+name)
        return data

    def exists(self,name):
        if self.archive is not None:return self.prefix+name in self.archive.NameToInfo
        return (self.path/name).is_file()

    def read(self,name):
        data=self.raw(name)
        expected=self.manifest.get('files',{}).get(name)
        actual=digest(data.replace(b'\r\n',b'\n') if self.legacy else data)
        if expected and actual!=expected:raise ValueError('Frozen source changed: '+name)
        return json.loads(data)

    def close(self):
        if self.archive is not None:self.archive.close()

    def __enter__(self):return self
    def __exit__(self,*args):self.close()
