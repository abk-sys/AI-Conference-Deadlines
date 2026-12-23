"""Registry of official-site adapters: one module per conference series."""
from importlib import import_module

from .base import Adapter

MODULES = ['aamas', 'acc', 'acl', 'aistats', 'allerton', 'alt', 'ccta', 'cdc', 'colt', 'corl', 'cvpr', 'eacl', 'ec', 'ecai', 'eccv', 'emnlp', 'eusipco', 'facct', 'focs', 'hri', 'hscc', 'icaps', 'icassp', 'iccv', 'icip', 'iclr', 'icme', 'icml', 'icra', 'ijcai', 'ijcnn', 'infocom', 'interspeech', 'isit', 'ismp', 'itw', 'kdd', 'l4dc', 'miccai', 'naacl', 'neurips', 'rss', 'sigir', 'stoc', 'uai', 'wacv', 'www']

ADAPTERS: dict[str, Adapter] = {}
for _name in MODULES:
    _mod = import_module(f"{__name__}.{_name}")
    for _obj in vars(_mod).values():
        if isinstance(_obj, type) and issubclass(_obj, Adapter) and _obj is not Adapter:
            ADAPTERS[_obj.series] = _obj()
