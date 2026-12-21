import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import os, sys, time, json
from kaggle.api.kaggle_api_extended import KaggleApi
from kagglesdk.competitions.types.competition_api_service import (
    ApiStartSubmissionUploadRequest, ApiCreateSubmissionRequest)

file_name = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'submission_merge.csv')
message = sys.argv[2] if len(sys.argv) > 2 else "Public frontier merge"
comp = "santa-2026"

api = KaggleApi()
api.authenticate()
print("authenticated; file size", os.path.getsize(file_name))

with api.build_kaggle_client() as kaggle:
    req = ApiStartSubmissionUploadRequest()
    req.competition_name = comp
    req.file_name = os.path.basename(file_name)
    req.content_length = os.path.getsize(file_name)
    req.last_modified_epoch_seconds = int(os.path.getmtime(file_name))
    t0 = time.time()
    resp = kaggle.competitions.competition_api_client.start_submission_upload(req)
    print("start upload", time.time() - t0, "s; token:", resp.token, "url:", resp.create_url[:200])
    t0 = time.time()
    status = api.upload_complete(file_name, resp.create_url, quiet=False)
    print("upload status", status, "in", time.time() - t0, "s")
    if str(status).endswith("COMPLETE") or "COMPLETE" in str(status):
        sreq = ApiCreateSubmissionRequest()
        sreq.competition_name = comp
        sreq.blob_file_tokens = resp.token
        sreq.submission_description = message
        t0 = time.time()
        sres = kaggle.competitions.competition_api_client.create_submission(sreq)
        print("create submission", time.time() - t0, "s:", sres)
    else:
        print("upload did not complete")
