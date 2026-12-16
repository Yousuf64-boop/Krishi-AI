"""Local CPU inference for the published crop-leaf ViT ONNX checkpoint."""
import os
from pathlib import Path
from functools import lru_cache
from threading import Lock
import warnings
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

MODEL_ID='wambugu71/crop_leaf_diseases_vit_onnx@72c3499e00355c651b534bd5eb8b90f35f015da4'
LABELS=('Corn___Common_Rust','Corn___Gray_Leaf_Spot','Corn___Healthy','Invalid','Potato___Early_Blight','Potato___Healthy','Potato___Late_Blight','Rice___Brown_Spot','Rice___Healthy','Rice___Leaf_Blast','Wheat___Brown_Rust','Wheat___Healthy','Wheat___Yellow_Rust')
CROPS=('Corn','Potato','Rice','Wheat')
MAX_BYTES=5*1024*1024
MAX_PIXELS=16_000_000
LOCK=Lock()
class InvalidImage(ValueError): pass
class ModelUnavailable(Exception): pass

def preprocess(upload):
    if upload.size>MAX_BYTES: raise InvalidImage('Image exceeds 5 MB.')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(upload) as im:
                if im.format not in ('JPEG','PNG','WEBP') or getattr(im,'n_frames',1)!=1: raise InvalidImage('Use a single JPEG, PNG or WebP photo.')
                if im.width*im.height>MAX_PIXELS or min(im.size)<64: raise InvalidImage('Use an image at least 64 × 64 and at most 16 megapixels.')
                image=ImageOps.exif_transpose(im).convert('RGB').resize((224,224),Image.Resampling.BILINEAR)
                x=np.asarray(image,dtype=np.float32)/255.0
                return np.ascontiguousarray(((x-.5)/.5).transpose(2,0,1)[None])
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError,Image.DecompressionBombWarning,ValueError) as exc:
        if isinstance(exc,InvalidImage): raise
        raise InvalidImage('Unreadable or unsafe image. Upload a clear JPEG, PNG or WebP photo.') from exc

@lru_cache(maxsize=1)
def _session():
    path=Path(os.getenv('DISEASE_MODEL_PATH','/models/crop_leaf_diseases_vit.onnx'))
    if not path.is_file(): raise ModelUnavailable('Disease model not installed. Run the documented model setup.')
    try:
        import onnxruntime as ort
        opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
        return ort.InferenceSession(str(path),sess_options=opts,providers=['CPUExecutionProvider'])
    except Exception as exc: raise ModelUnavailable('Disease model could not be loaded.') from exc

def summarize(logits,expected_crop):
    x=np.asarray(logits,dtype=np.float64).reshape(-1)
    if x.size!=len(LABELS) or not np.isfinite(x).all(): raise ModelUnavailable('Unexpected disease model output.')
    p=np.exp(x-x.max());p/=p.sum(); order=np.argsort(-p); best=int(order[0]);label=LABELS[best]
    crop,_,condition=label.partition('___'); confidence=float(p[best]); margin=confidence-float(p[order[1]])
    accepted=label!='Invalid' and crop==expected_crop and confidence>=.70 and margin>=.15
    alternatives=[{'label':LABELS[int(i)].replace('___',' · ').replace('_',' '),'score':round(float(p[i])*100,2)} for i in order[:3]]
    reason='Model result is consistent with selected crop.' if accepted else 'Image is unsupported, crop does not match, or model scores are inconclusive. Retake the image or consult an expert.'
    return {'status':'screening_result' if accepted else 'inconclusive','crop':expected_crop,'condition':condition.replace('_',' ') if accepted else None,'score':round(confidence*100,2),'alternatives':alternatives,'model':MODEL_ID,'message':reason,'guidance':'Inspect multiple plants, photograph symptoms on both leaf surfaces, record recent weather and symptom progression, and seek agricultural extension advice before treatment. A healthy-looking result does not rule out disease.'}

def predict(upload,expected_crop):
    if expected_crop not in CROPS: raise InvalidImage('Choose maize, potato, rice or wheat.')
    tensor=preprocess(upload)
    with LOCK:
        session=_session()
        try: logits=session.run(None,{session.get_inputs()[0].name:tensor})[0]
        except Exception as exc: raise ModelUnavailable('Disease inference failed.') from exc
    return summarize(logits,expected_crop)


def for_display(result):
    """Avoid specific maize disease claims, including on records saved before this change."""
    if result.get("crop") != "Corn":
        return result
    safe = dict(result, alternatives=[])
    if result.get("condition") in ("Gray Leaf Spot", "Common Rust"):
        safe.update(status="inconclusive", condition=None, message=(
            "Possible maize leaf symptoms. The model confused northern leaf blight with "
            "other diseases in testing. A specific disease label is withheld."))
    return safe
