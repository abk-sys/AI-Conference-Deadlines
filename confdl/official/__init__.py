"""Registry of official-site adapters: one module per conference series."""
from importlib import import_module

from .base import Adapter

MODULES = ['aamas', 'acl', 'aistats', 'colt', 'corl', 'cvpr', 'eacl', 'ecai', 'eccv', 'emnlp', 'facct', 'hri', 'icaps', 'icassp', 'iccv', 'iclr', 'icme', 'icml', 'icra', 'ijcai', 'ijcnn', 'interspeech', 'kdd', 'l4dc', 'miccai', 'naacl', 'neurips', 'rss', 'sigir', 'uai', 'wacv', 'www']

ADAPTERS: dict[str, Adapter] = {}
for _name in MODULES:
    _mod = import_module(f"{__name__}.{_name}")
    for _obj in vars(_mod).values():
        if isinstance(_obj, type) and issubclass(_obj, Adapter) and _obj is not Adapter:
            ADAPTERS[_obj.series] = _obj()
