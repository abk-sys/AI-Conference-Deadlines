"""Registry of official-site adapters: one module per conference series."""
from importlib import import_module

from .base import Adapter

MODULES = ['acl', 'aistats', 'colt', 'cvpr', 'ecai', 'eccv', 'emnlp', 'facct', 'icassp', 'iccv', 'iclr', 'icme', 'icml', 'ijcai', 'ijcnn', 'interspeech', 'kdd', 'naacl', 'neurips', 'rss', 'sigir', 'uai', 'wacv']

ADAPTERS: dict[str, Adapter] = {}
for _name in MODULES:
    _mod = import_module(f"{__name__}.{_name}")
    for _obj in vars(_mod).values():
        if isinstance(_obj, type) and issubclass(_obj, Adapter) and _obj is not Adapter:
            ADAPTERS[_obj.series] = _obj()
