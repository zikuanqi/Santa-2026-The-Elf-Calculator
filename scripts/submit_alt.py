import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import os, sys, time, json
import requests
from kaggle.api.kaggle_api_extended import KaggleApi
from kagglesdk.competitions.types.competition_api_service import (
    ApiStartSubmissionUploadRequest, ApiCreateSubmissionRequest)

file_name = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'submission_merge.csv')
message = sys.argv[2] if len(sys.argv) > 2 else "Public frontier merge"
comp = "santa-2026"

api = KaggleApi()
api.authenticate()
size = os.path.getsize(file_name)
print("authenticated; file size", size, flush=True)

with api.build_kaggle_client() as kaggle:
    req = ApiStartSubmissionUploadRequest()
    req.competition_name = comp
    req.file_name = os.path.basename(file_name)
    req.content_length = size
    req.last_modified_epoch_seconds = int(os.path.getmtime(file_name))
    t0 = time.time()
    resp = kaggle.competitions.competition_api_client.start_submission_upload(req)
    print("start upload", round(time.time() - t0, 2), "s; token:", resp.token[:30], flush=True)
    url = resp.create_url
    alt = url.replace("www.googleapis.com", "storage.googleapis.com")
    print("upload url host:", url.split("/")[2], "->", alt.split("/")[2], flush=True)

    with open(file_name, "rb") as f:
        data = f.read()
    t0 = time.time()
    try:
        r = requests.put(alt, data=data, headers={"Content-Type": "application/octet-stream"},
                         timeout=(30, 300))
        print("PUT", r.status_code, round(time.time() - t0, 2), "s", r.text[:300], flush=True)
        ok = r.status_code in (200, 201)
    except Exception as e:
        print("PUT exception", e, flush=True)
        ok = False

    if not ok:
        # fall back to original host just in case
        try:
            r = requests.put(url, data=data, headers={"Content-Type": "application/octet-stream"},
                             timeout=(30, 300))
            print("PUT orig", r.status_code, r.text[:200], flush=True)
            ok = r.status_code in (200, 201)
        except Exception as e:
            print("PUT orig exception", e, flush=True)

    if ok:
        sreq = ApiCreateSubmissionRequest()
        sreq.competition_name = comp
        sreq.blob_file_tokens = resp.token
        sreq.submission_description = message
        t0 = time.time()
        sres = kaggle.competitions.competition_api_client.create_submission(sreq)
        print("create submission", round(time.time() - t0, 2), "s:", sres, flush=True)
    else:
        print("upload failed", flush=True)
