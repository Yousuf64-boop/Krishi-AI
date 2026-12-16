"""Fetch the published ONNX model at a fixed revision; check format and size."""
import os, hashlib, tempfile
from pathlib import Path
import requests
URL='https://huggingface.co/wambugu71/crop_leaf_diseases_vit_onnx/resolve/72c3499e00355c651b534bd5eb8b90f35f015da4/crop_leaf_diseases_vit.onnx'
path=Path(os.getenv('DISEASE_MODEL_PATH','/models/crop_leaf_diseases_vit.onnx'));path.parent.mkdir(parents=True,exist_ok=True)
with requests.get(URL,stream=True,timeout=(15,120)) as r:
    r.raise_for_status(); h=hashlib.sha256();size=0
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            for chunk in r.iter_content(1024*1024):
                size+=len(chunk)
                if size>30_000_000:raise ValueError('Model exceeds size limit')
                f.write(chunk);h.update(chunk)
            if not 20_000_000<=size<=25_000_000:raise ValueError('Unexpected checkpoint size')
            if h.hexdigest() != "3cb2ede8723dcbcd70db7d5bb99cc0d61466c304b2c91b26f2d0d54db9fb75f3":
                raise ValueError("Unexpected model digest")
            f.flush()
            import onnxruntime as ort
            import numpy as np
            session=ort.InferenceSession(str(tmp),providers=['CPUExecutionProvider'])
            out=session.run(None,{session.get_inputs()[0].name:np.zeros((1,3,224,224),dtype=np.float32)})[0]
            if out.shape!=(1,13) or not np.isfinite(out).all():raise ValueError('Invalid model output')
            f.close()
            os.chmod(tmp,0o644);tmp.replace(path)
            print('Verified model shape; SHA256:',h.hexdigest())
        finally:
            f.close()
            tmp.unlink(missing_ok=True)
