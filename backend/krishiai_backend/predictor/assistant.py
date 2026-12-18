"""Read-only account lookups, crop notes and optional local generation."""
import os
import re
import requests
from .models import DiseaseScan, FarmTask, Recommendation
from .regional.models import REGIONAL_VERSIONS


def lookup(request, question):
    from .views import _CROP_RULES
    q = question.casefold()
    if any(w in q for w in ("ndvi", "satellite", "vegetation")):
        scene = request.session.get("last_scene")
        if not scene:
            return ("Open Satellite intelligence and retrieve a live scene. NDVI measures greenness. "
                    "A saved demonstration scene never replaces your observations.", "NDVI guide")
        return (f"Your last retrieved scene, {scene['scene']} ({scene['timestamp'][:10]}), "
                f"at {scene['lat']:.4f}, {scene['lon']:.4f} averaged {scene['ndvi']:.3f} NDVI. "
                f"{scene['valid_percent']}% of pixels passed the land mask. "
                "Check crop stage and recent harvest before interpreting greenness.", "Sentinel-2 · current session")
    if any(w in q for w in ("scan", "disease", "leaf", "pest", "রোগ", "बीमारी")):
        scan = DiseaseScan.objects.filter(owner=request.user).order_by("-pk").first()
        if scan is None:
            return ("No saved leaf scan. Open Disease screening and upload a clear single leaf of rice, wheat, maize or potato.", "Your leaf scans")
        from .services.disease_service import for_display
        s = for_display(scan.result)
        label = s.get("condition") or "inconclusive"
        return (f"Latest {s['crop']} screen on {scan.created_at.date()}: {label}. "
                "This is a visual screening result. Check multiple plants and seek expert confirmation.", "Your leaf scans")
    if any(w in q for w in ("task", "to-do", "due", "কাজ", "कार्य")):
        tasks = FarmTask.objects.filter(farm__owner=request.user, done=False).order_by("due", "pk")[:5]
        return ("\n".join(f"{t.due} · {t.title}" for t in tasks) or "No pending tasks.", "Your next five tasks")
    if re.search(r"\b(rl|linucb|bandit|reinforcement learning)\b", q):
        record = Recommendation.objects.filter(
            owner=request.user, model_version__in=REGIONAL_VERSIONS
        ).order_by("-pk").first()
        decision = record.inputs.get("bandit") if record else None
        if not decision:
            return ("Run a new regional ranking to compare LinUCB with the soft vote.", "Regional model history")
        return (f"{record.inputs['district']}, {record.inputs['season']}. The soft vote ranked "
                f"{record.results[0]['name']} first. LinUCB chose {decision['crop']} "
                f"(rank {decision['original_rank']} of {decision['candidates']}). "
                "It learned from matching historical planted-area leaders. It cannot predict profit.",
                "Regional model history")
    if any(w in q for w in ("why that crop", "why this crop", "why did", "explain my", "why was", "compare my")):
        record = Recommendation.objects.filter(owner=request.user).order_by("-pk").first()
        if not record or not record.results:
            return ("Run Crop Recommendation first, then ask why that crop ranked first.", "Your crop history")
        if record.model_version in REGIONAL_VERSIONS:
            x, top = record.inputs, record.results[0]
            f = x["features"]
            prior = x.get("last_leader")
            context = (f"Prior area leader: {prior['crop']} in {prior['year']}. "
                       if prior else "Training excluded this district. ")
            return (f"{top['name']} ranked first in {x['district']} for {x['season']}. Random Forest scored it "
                    f"{top['forest']}% and KNN {top['knn']}%. We weight the forest twice as much. "
                    f"Your scenario used {f['rainfall_mm']:g} mm seasonal rainfall and "
                    f"{f['temp_mean_c']:g} °C. {context}"
                    "The target is historical planted area leadership, not yield or suitability.",
                    "Regional model history")
        from .crop_models import dataset
        import numpy as np
        crop = record.results[0]["name"]
        x, y = dataset()
        rows = x[y == crop.lower()]
        details = []
        for name, i in (("rainfall",5), ("humidity",6), ("pH",3)):
            if len(rows) and name in record.inputs:
                low,high = np.percentile(rows[:,i],[10,90])
                details.append(f"{name}: {record.inputs[name]:g} vs {low:.1f}–{high:.1f}")
        return (f"{crop} ranked first. Your inputs compared with the middle 80% of {crop} examples:\n"
                + "\n".join(details) + "\nThese are dataset ranges, not thresholds or causal explanations.",
                "Your crop history + benchmark percentiles")
    if any(w in q for w in ("recommend", "what should i grow", "my crop", "ফসল", "फसल")):
        record = Recommendation.objects.filter(owner=request.user).order_by("-pk").first()
        if not record or not record.results:
            return ("Run Crop Recommendation with measured soil and climate inputs to see your ranking here.", "Your crop history")
        choices = ", ".join(f"{r['name']} ({r['confidence']}%)" for r in record.results[:3])
        if record.model_version in REGIONAL_VERSIONS:
            x = record.inputs
            return (f"{x['district']}, {x['season']} · {choices}. These are scores for which crop "
                    "would lead by planted area in similar historical conditions.", "Regional model history")
        return (f"On {record.created_at.date()} your top matches were {choices}. "
                "These scores describe model preference. They cannot predict harvest success.", "Your crop history")
    if any(w in q for w in ("fertiliz", "fertilis", "soil", "npk", "মাটি", "मिट्टी")):
        return ("Get a soil test for N, P, K and pH. Ask a local agronomist about fertilizer selection and dosage.", "rule-based guidance")
    for crop, rules in _CROP_RULES.items():
        if re.search(r"\b"+re.escape(crop)+r"\b", q):
            return (f"{crop.title()} · typical duration {rules['growing_duration']}, "
                    f"sowing window {rules['best_sowing_month']}, water needs {rules['water_requirement']}. "
                    "These generic ranges can vary by variety and region. Check your local calendar.", "KrishiAI crop rules")
    if any(w in q for w in ("rain", "weather", "irrigat")):
        return ("Open Weather for dated provider data. Check local forecasts and measured soil moisture before irrigating.", "Weather guide")
    if any(w in q for w in ("price", "market", "profit")):
        return ("Use dated observations in Markets and compare them with your Farm Ledger. Recorded cash flow is historical.", "Market guide")
    return ("I can look up your latest recommendation, NDVI, leaf scan or next tasks. You can also ask about a crop such as rice.", "KrishiAI help")


def reply(request, question):
    answer, source = lookup(request, question)
    model = os.getenv("OLLAMA_MODEL", "").strip()
    # Keep account notes, locations, farm history and scans out of generative prompts.
    if not model or source not in ("KrishiAI crop rules", "NDVI guide", "Weather guide", "Market guide"):
        return {"answer":answer, "source":source}
    url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/") + "/api/chat"
    instruction = ("Answer the farming question in the user's language in at most three sentences. "
                   "Use only the following reference. If it is insufficient say so. Never prescribe treatments, "
                   "dosages, or invent live measurements. Reference: " + answer)
    try:
        response = requests.post(url, json={"model":model, "stream":False,
            "messages":[{"role":"system","content":instruction},{"role":"user","content":question}],
            "options":{"temperature":0,"num_predict":160}}, timeout=(2,18), allow_redirects=False)
        response.raise_for_status()
        text = response.json()["message"]["content"]
        if isinstance(text,str) and text.strip():
            return {"answer":text.strip()[:1600], "source":f"AI summary · {source}", "reference":answer}
    except (requests.RequestException, ValueError, KeyError, TypeError):
        pass
    return {"answer":answer, "source":source + " · local AI offline"}
